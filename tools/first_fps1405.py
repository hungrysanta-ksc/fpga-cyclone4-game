# SPDX-License-Identifier: MIT
"""Reset-phase sweep with a real first-generation ARM packet stream and SNES PPU.
Use the same head/credit rules as the steady-state replay, starting at READY.
"""
from prepare_fps1405 import OUT,LAST04,PREVIOUS,RTL,TREE
from replay_fps1405 import scene,flow,patch,prev,Timed
from prepare_fps1404 import PRIOR
from capture_fps1404 import state
from plan_cart1106 import fields
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import sys,json

def early():
    wire=json.loads((RTL/'u12/d1.json').read_bytes())
    def parts(k):return fields(k,OUT=RTL/'wide1',edition=1117)
    def pattern(k):return state(k)[784:4880]
    with patch.dict(flow.wire,wire),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',pattern):
        seq,_,d=flow.frames(12,sequence=(10,11,12))
    # The immediate pair after the cold capture is only used for checking
    # the map banks at exit. Always assume both later CHR pages need refresh.
    return prev.narrow(seq,[list(range(32))]*2),flow.schedule(RTL/'wide1','u10')[1],d

def schedule(fw,mode,key):
    seq,slots,d=early() if key==10 else scene(key)
    with patch.object(flow,'Track',Timed),patch.object(flow,'ClockPeer',prev.Probe):
        _,_,u=flow.run(fw,mode,seq,16000,26000,slots,d)
    packets=[tx for tx in u.trace if tx[0]==225]
    times=[(a,b,n) for op,a,b,n in u.edges if op==225]
    assert len(times)==len(packets)
    table=[]; tile=0
    for i,(tx,(a,b,n)) in enumerate(zip(packets,times),1):
        assert n==len(tx) and int.from_bytes(tx[9:11],'little')==1
        op=tx[1]
        gate=max(i-4,tile if op==7 else 0)
        if op==7:tile=i
        table.append((round(b*21.47727/84),max(0,gate),round((b-a)*21.47727/84)))
        if op==3:break
    assert b==u.seals[0]
    class Captured:
        def __init__(self,*args):self.uc,self.symbols,self.trace=u.uc,u.symbols,u.trace
        def restart(self,stream):assert stream is seq
        def play_frame(self,i):return len(u.seals)==3
    header='local sends={'+','.join('{%d,%d,%d}'%v for v in table)+'}\n'
    header+='local e0=%d;local stamp=nil;local slip=0;local retired={};local offered=false\n'%round((flow.overhead(fw,mode)/84+160/5.25)*21.47727)
    def instrument(script):
        watch=flow.timed.__globals__['measure'].__globals__['watch']
        s=watch(script).replace('generation~=2','generation~=nil').replace('generation==2','generation==nil')
        assert s.count('    if not packet then')==1
        s=s.replace('    if not packet then','''    if not generation and not packet then
      local e=sends[index+1]
      local due=stamp+e[1]+slip
      if e[2]>0 then
        local later=assert(retired[e[2]])+e0+e[3]
        if later>due then slip=slip+later-due;due=later end
      end
      if emu.getState().masterClock<due then return 0 end
      if index+1==#sends then event("wire",due) end
    end
    if not packet then''')
        s=s.replace('event("retire",index','retired[index]=emu.getState().masterClock;event("retire",index')
        return header+s+'''
cb(w,0x7000,0x7000,function(a,v)
 if v==3 then stamp=emu.getState().masterClock end
 event("stage",v)
end)
'''
    return seq,Captured,instrument,sha256(b''.join(packets[:len(table)])).hexdigest(),round(b/84000,5)

def one(root,fw,seq,instrument,mode,args):
    image,off=args
    binary=bytearray.fromhex((image/TREE/'sink-program.hex').read_text())
    if off:
        binary[0x13fc:0x13fe]=bytes.fromhex('00 9b')
        binary[0x1b00:0x1b0d]=bytes.fromhex('18 fb c2 10 a2')+off.to_bytes(2,'little')+bytes.fromhex('ca d0 fd 4c 00 80')
    folder=root/f'{image.parent.name}-{off}'
    folder.mkdir(exist_ok=True,parents=True)
    test=folder/'sink.hex'
    test.write_text(binary.hex('\n')+'\n')
    flow.consumer.run(fw,mode,seq,{},folder,board=160,instrument=instrument,sink=test)
    lines=[(q[0],*map(int,q[1:])) for q in map(str.split,(folder/'events').read_text().splitlines())]
    lines=lines[:next(j for j,q in enumerate(lines) if q[0]=='final')+1]
    ready=next(q for q in lines if q[0]=='stage' and q[-1]==3)
    start=ready[1]
    wire=next(q[-1] for q in lines if q[0]=='wire')
    head=next(q[1] for q in lines if q[0]=='head' and q[4]==3)
    init=[q[4] for q in lines if q[0]=='start' and q[1]<start]
    assert init==[2048,2048]
    dma=[q for q in lines if q[0]=='start' and q[1]>start]
    end=[q for q in lines if q[0]=='enddma' and q[1]>start]
    assert len(dma)==len(end) and all(a[3]==b[3] for a,b in zip(dma,end))
    post=[(a,b) for a,b in zip(dma,end) if a[1]>=head]
    pub=next(q for q in lines if q[0]=='publish' and q[1]>end[-1][1])
    ack=lines[-1][1]
    assert wire<=head<post[0][0][1]<end[-1][1]<pub[1]<ack
    ms=lambda v:round(v/21477.27,5)
    at=lambda v:ms(v-start)
    busy=sum(b[1]-a[1] for a,b in post)
    idle=sum(a[1]-b[1] for (_,b),(a,_) in zip(post,post[1:]))
    return dict(skew=off,ready_line=ready[2],init=init,wire=at(wire),head=at(head),
        first=at(dma[0][1]),pre=sum(v[4] for v in dma if v[1]<head),
        queue=ms(head-wire),setup=ms(post[0][0][1]-head),post=at(post[0][0][1]),
        bytes=sum(a[4] for a,b in post),busy=ms(busy),between=ms(idle),last=at(end[-1][1]),
        to_visible=ms(pub[1]-end[-1][1]),pub=at(pub[1]),line=pub[2],
        tail=ms(ack-pub[1]),ack=at(ack),wire_ack=ms(ack-wire),
        dma=[[at(a[1]),at(b[1]),*a[2:]] for a,b in zip(dma,end)])

def main(key,mode,count):
    offsets=[v['skew'] for v in json.loads((LAST04/'boot-0.json').read_bytes())][:count]
    fw=OUT/sys.argv[4]
    seq,cpu,hook,digest,requested=schedule(fw,mode,key)
    root=fw/'first'/f'{key}-{mode}'
    report=dict(case=key,mode=mode,planned_seal=requested,digest=digest)
    # Exercise the installed phase image, at all sixteen startup offsets.
    with patch.object(flow.consumer,'Trial',cpu),ThreadPoolExecutor(3) as pool:
        for name,img in [('phase',RTL)]:
            rows=report[name]=list(pool.map(lambda arg:one(root,fw,seq,hook,mode,arg),[(img,k) for k in offsets]))
            for metric in ('wire','head','post','pub','ack','wire_ack'):
                print(name,metric,[v[metric] for v in rows])
    (root/'stats.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
