# SPDX-License-Identifier: MIT
"""Compare same scene data in 1415 and 1416, then replay the queue on 65816."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json,sys
import verify_fps1415 as prev
from prepare_fps1416 import BASE,ARM,OUT,RTL,TREE
from plan_cart1106 import blocks
from verify_fps1371 import layout,decode
from wire_galaga1304 import Trial
from consumer_fps1371 import instrument
from consumer_galaga1310 import run

def stream(scene):
    if scene in prev.SCENES:return prev.stream(scene,True)
    assert scene=='closed'
    return [blocks([[0]*33,[0]*224,[],[],[0]*224,[15]*32,[],[]],generation=i) for i in range(1,4)]

def profile(k):
    return BASE if k=='scroll' else OUT/k

def cpu(job):
    scene,k,delay=job
    key=f'{scene}-{k}-{delay}'
    root=profile(k)
    folder=OUT/'cpu'/key
    sink=RTL/TREE/'sink-program.hex'
    assert sink.read_bytes()==(prev.BOARD/TREE/'sink-program.hex').read_bytes()
    stats=run(root,'debug',stream(scene),layout(root,'debug'),folder,delay,
              board=164,sink=sink,instrument=instrument)
    start,stop=stats[1]['final'],stats[2]['final']
    rows=[l.split() for l in (folder/'events').read_text().splitlines()]
    seal=next(int(q[1]) for q in rows if q[0]=='head' and q[4]=='3' and q[-1]=='3')
    dma=[list(map(int,q[1:])) for q in rows if q[0]=='dma']
    assert all(start<=t<stop and b>0 for t,_,_,b in dma)
    return key,dict(ack_ms=round((stop-start)/21477.27,4),interval=round((stop-start)/357366),
                    line=stats[2]['line'],residual=sum(b for t,_,_,b in dma if t>=seal),
                    seal_ms=round((stop-seal)/21477.27,4),clocks=stats[2]['clocks'])

def oam(tx):
    expanded=bytearray()
    for q in tx:
        if q[0]!=225 or q[2]!=4:continue
        if q[1]==9:
            assert not expanded
            return q
        length=int.from_bytes(q[15:17],'little')
        assert len(expanded)==int.from_bytes(q[11:13],'little')
        assert q[1] in (2,8)
        expanded+=q[17:-2]*(length//4 if q[1]==8 else 1)
    assert len(expanded)==544
    return bytes(expanded)

def traces(root,mode,seq):
    peer=Trial(root,mode,layout(root,mode))
    peer.restart(seq)
    peer.uc.mem_write(peer.symbols['nes_board_id'],bytes([164]))
    tx=[]
    for i in range(1,4):
        j=len(peer.trace)
        assert peer.play_frame(i)
        tx.append(peer.trace[j:])
    return tx

def receipts(k):
    # Count full input returns between SEAL and the E0 that sees its ACK.
    out={}
    for scene in ('walk','late'):
        seq=stream(scene)
        for delay in (2,8,40):
            peer=Trial(profile(k),'debug',layout(profile(k),'debug'))
            peer.restart(seq)
            peer.uc.mem_write(peer.symbols['nes_board_id'],bytes([164]))
            peer.peer.delay=delay
            rows=[]
            pending=None
            def probe(tx,now):
                nonlocal pending
                answer=exchange(tx,now)
                if tx[:2]==bytes([225,3]):
                    pending=[now,peer.peer.pending[-1][0],peer.ahead,0]
                if tx[0]==224 and pending:
                    pending[3]+=1
                    if peer.peer.sent==peer.peer.retired:
                        rows.append(dict(after_ready_ops=now-pending[1],blocks=peer.ahead-pending[2],polls=pending[3]))
                        pending=None
                return answer
            exchange=peer.peer.exchange
            peer.peer.exchange=probe
            for i in range(1,4):assert peer.play_frame(i)
            assert len(rows)==3 and pending is None
            out[scene+'-'+str(delay)]=rows[:2]
    return 'receipts-'+k,out

def compare(job):
    scene,k=job
    result={}
    root=profile(k)
    seq=stream(scene)
    for mode in ('debug','release'):
        old=traces(BASE,mode,seq)
        new=traces(root,mode,seq)
        for a,b in zip(old,new):
            assert oam(a)==oam(b)
            assert decode(a)==decode(b)
            if scene=='closed':
                assert decode(b)=={(0,0):(bytes([0x82]),())}
                assert sum(q[0]==233 for q in b)==1
        for delay in (2,8):
            result[f'{mode}-{delay}']=prev.arm(root,mode,seq,delay)
    return f'{scene}-{k}',result

def resume(k):
    # A dirty backdrop followed by a clean receipt must not let either
    # target bank resurrect pre-transition patterns.
    out={}
    for mode in ('debug','release'):
        for scene in ('walk','late'):
            frames=stream(scene)
            frames[1]=stream('closed')[1]
            frames[2]=blocks(prev.part(prev.SCENES[scene][2],True),generation=3)
            full=traces(profile(k),mode,frames)
            header=bytearray(frames[2][0])
            header[11]|=8
            frames[2][0]=bytes(header)
            reuse=traces(profile(k),mode,frames)
            assert decode(reuse[1])=={(0,0):(bytes([0x82]),())}
            assert len(decode(full[2]))>1
            assert decode(full[2])==decode(reuse[2]), (scene,len(decode(full[2])),len(decode(reuse[2])))
            out[mode+'-'+scene]=len(decode(full[2]))
    return 'resume-'+k,out

def guards(k):
    root=profile(k)
    return 'guards-'+k,{f'{mode}-{fault}':prev.arm(root,mode,stream('walk'),4,fault)
                        for mode in ('debug','release') for fault in ('identity','stop')}

def pixels(k):
    with patch.object(prev,'BOARD',RTL),patch.object(prev,'ARM',profile(k)):
        return 'pixels-'+k,{str(n):prev.picture(n,True) for n in (1204,3514)}

if __name__=='__main__':
    job,*names=sys.argv[1:]
    scenes=['walk','late','wrap','closed']
    with ProcessPoolExecutor(3) as pool:
        if job=='cpu':
            tasks=pool.map(cpu,[(s,k,d) for k in names for s in scenes for d in (5000,9000,13000,17000,21000)])
        elif job=='compare':
            tasks=pool.map(compare,[(s,k) for k in names for s in scenes])
        else:
            assert job in ('guards','pixels','receipts','resume')
            tasks=pool.map(globals()[job],names)
        for key,result in tasks:
            (OUT/('data-'+key+'.json')).write_text(json.dumps(result,indent=2))
            print('PASS',key,flush=True)
