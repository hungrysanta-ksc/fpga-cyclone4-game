# SPDX-License-Identifier: MIT
"""Replay compressed D1 at fixed capture/receipt phases through RUN and the linked PPU consumer."""
from arm_fps1380 import OUT,BASE
from ahead_fps1379 import Held,layout,REGS,driver,sha256
from clock_fps1378 import ref,timed,patch
from test_fps1380 import parts
import json,sys
from functools import lru_cache
from measure_fps1370 import ClockPeer,schedule
import consumer_galaga1310 as consumer
import capture_fps1380
from run_nes_input_arm1192 import crc

wire=json.loads((OUT/'bus2/d1.json').read_bytes())
def frames(end,near=False,*,sequence=None):
    if near:
        wire.update(json.loads((OUT/'bus3/d1.json').read_bytes()))
    keys=['u'+str(i) for i in (sequence or ((end-4,end-2,end) if near else (max(end-30,1455),end-15,end)))]
    masks=[255]+[sum(17<<j for j in range(4) if ref.pattern(x)[1024*j:1024*j+1024]!=ref.pattern(y)[1024*j:1024*j+1024]) for x,y in zip(keys,keys[1:])]
    with patch.object(ref,'part',parts):
        flat=ref.make(keys,masks)
    seq=[]
    for g,key in enumerate(keys,1):
        q=[]
        for clocks,raw in wire[key]:
            b=bytearray.fromhex(raw)
            i=0
            while i<len(b):
                tag=int.from_bytes(b[i:i+2],'big')
                b[i+2:i+4]=g.to_bytes(2,'big')
                if tag==65535:break
                if tag==0xe000:
                    assert b[:4]==flat[g-1][0][:4]
                    # Original snapshot geometry must match. Only rebind
                    # the dirty flags for the new three-frame history.
                    assert b[4:12]==ref.blocks(parts(key),generation=g)[0][4:12]
                    b[4:12]=flat[g-1][0][4:12]
                i+=4+[2,1,7,5,7,1,2,8][tag>>13]
            assert i<=len(b),(key,b.hex(),i)
            q.append(bytes(b))
        seq.append(q)
    return seq,flat,[[c for c,_ in wire[k]] for k in keys]

class Track(Held):
    ready_at=0
    def status(self):
        rx=super().status()
        if self.spi_op==208 and (rx[2]&1) and self.spi_start<self.ready_at:
            data=rx[1:2]+bytes(1)+rx[3:5]+bytes(2)
            return bytes(1)+data+bytes([crc(data,8)])
        return rx
    def transfer(self,u,pc,size,user):
        n=u.reg_read(REGS[3])
        self.spi_op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        self.spi_start=self.now+2*(self.insns-self.prior)
        super().transfer(u,pc,size,user)
        if self.spi_op in (210,211) and self.index<len(self.blocks):
            self.ready_at=self.now+self.delays[self.cursor-1][self.index]
        if hasattr(self,'bus1379') and self.bus1379[-1][0]==225:
            self.sizes.append(n)

@lru_cache(None)
def overhead(fw,mode):return driver(fw,mode,225,211)
def run(fw,mode,seq,lag,ready,slots,delays):
    t=Track(fw,mode,layout(fw,mode))
    t.change=round(overhead(fw,mode)-31.3*84)
    t.bus1379=[];t.seals=[];t.sizes=[];t.offer=10**12;t.lag=lag;t.ready_us=ready
    assert list(map(len,seq))==list(map(len,delays))
    t.delays=delays
    t.restart(seq)
    t.peer=ClockPeer(slots,0,0)
    t.bus1379.clear()
    for g in (1,2,3):
        pos=len(t.sizes)
        t.peer.stats.clear()
        assert t.play_frame(g) and t.peer.active_gen==g and t.peer.sent==t.peer.retired
    def times(code):return [at for op,at,g in t.bus1379 if op==code]
    origin=t.seals[1]+lag*84
    delta=lambda x:round((x-origin)/84,2)
    e=times(225)
    ea=times(234)[1]
    d2=times(210)[-len(seq[2]):]
    assert max(ea,d2[-2])<times(211)[2]<d2[-1]<e[pos]
    assert len(times(209))==len(times(210))==sum(map(len,seq))
    assert times(209)[-len(seq[2])]>=t.offer
    kinds=[tx[1] for tx in t.trace if tx[0]==225]
    assert len(kinds)==len(e)==len(t.sizes)
    rows=[(i+1,(e[i]-e[pos])/84,kinds[i],0,t.sizes[i]) for i in range(pos,len(e))]
    return dict(ea=delta(ea),d2=delta(d2[-1]),first=delta(e[pos]),seal=delta(e[-1]),
        ahead=sum(x<ea for x in d2),poll=sum(t.seals[1]<x<ea for x in times(224)),
        blocks=len(d2),stats=dict(t.peer.stats),output=sha256(b''.join(t.trace)).hexdigest()),rows,t
def main(name,mode,end,lag,ready,*offsets,results=None):
    fw=OUT/name
    near=end<0
    orig=ref.far.state
    with patch.object(ref.far,'state',lambda key:capture_fps1380.state(key) if (OUT/'capture'/(key+'.trace')).exists() else orig(key)):
        seq,flat,delays=frames(abs(end),near)
    slots=schedule(OUT.parent/'nes-window1375/fit03/wide1','u1470' if abs(end)<2000 else 'u3000')[1]
    r,rows,t=run(fw,mode,seq,lag,ready,slots,delays)
    class Captured:
        def __init__(self,*args):
            self.uc=t.uc;self.symbols=t.symbols;self.trace=t.trace
        def restart(self,stream):assert stream is seq
        def play_frame(self,i):return len(t.seals)==3
    print(name,mode,end,lag,ready,r,flush=True)
    folder=(results or OUT/name)/'timed'/f'{mode}-{end}-{lag}-{ready}'
    folder.mkdir(parents=True,exist_ok=True)
    r['intervals']={}
    for d in offsets:
        with patch.object(consumer,'Trial',Captured):
            v=timed(fw,seq,folder/str(d),rows,overhead(fw,mode)/84,0,round(d+r['first']),mode)
        r['intervals'][d]={k:v[k] for k in ('vb','line','pub','seal_head','ack_interval_ms','preseal')}
        print(d,r['intervals'][d],flush=True)
    (folder/'result.json').write_text(json.dumps(r,indent=2))
if __name__=='__main__':main(*sys.argv[1:3],*map(int,sys.argv[3:]))
