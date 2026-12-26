# SPDX-License-Identifier: MIT
"""Reapply measured third-frame head times once, then re-run the 65816.
This is a queue timing sensitivity test, not continuous board emulation."""
from replay_fps1405 import *
from sweep_fps1382 import Probe
from collections import Counter,defaultdict,deque
from hashlib import sha256

def measure(args):
    name,mode,k=args
    end,ready=map(int,k.split('/'))
    root=PREVIOUS if name=='prior' else BASE if name=='base' else OUT/name
    key=k.replace('/','-')+'-'+mode
    folder=OUT/'timing'/name/key
    if not (folder/'events').exists():folder=root.parent/'timing'/root.name/key
    out=OUT/'credit'/name/key
    final=out/'result.json'
    if final.exists():return
    events=[q.split() for q in (folder/'events').read_text().splitlines()]
    heads={int(q[3]):(int(q[1]),int(q[4])) for q in events if q[0]=='head' and q[-1]=='3'}
    spans={int(q[3]):int(q[1])-heads[int(q[3])][0] for q in events if q[0]=='retire' and q[-1]=='3'}
    # Service times belong to a specific operation and section. A map
    # and tile can change relative priority after receipt feedback.
    costs=defaultdict(deque)
    for event in events:
        if event[0]=='head' and event[-1]=='3':
            costs[int(event[4]),int(event[5])].append(spans[int(event[3])])
    class Service(Probe):
        last_due=0
        def advance(self,t):
            if self.generation==3 and self.pending:
                # E0 and E8 observe only work completed before CS.
                # Held keeps the final SEAL on transaction time.
                if self.pending[-1][1][0]==3:
                    seal=self.pending.pop()
                    super().advance(self.start)
                    self.pending.append(seal)
                    if len(self.pending)>1:return
                else:t=self.start
            super().advance(t)
        def exchange(self,tx,t):
            rx=super().exchange(tx,t)
            if self.generation==3 and tx[0]==225:
                duration=costs[tx[1],tx[2]].popleft()
                if tx[1]!=3:
                    self.last_due=max(self.now,self.last_due)+round(duration*22/21.47727)
                    self.pending[-1]=(self.last_due,self.pending[-1][1])
            return rx
    seq,slots,delays=scene(end)
    with patch.object(flow,'ClockPeer',Service),patch.object(flow,'Track',Timed):
        r,rows,t=flow.run(root,mode,seq,*timing_phase(ready),slots,delays)
    old=json.loads((folder/'row.json').read_bytes())
    assert not any(costs.values())
    packets=sorted(bytes(x[:3]+x[4:-2]) for x in t.trace if x[0]==225)
    assert sha256(b''.join(sha256(x).digest() for x in packets)).hexdigest()==old['payloads']
    assert sha256(b''.join(x for x in t.trace if x[0]!=225)).hexdigest()==old['tile_order']
    area=t.seals[1]+t.lag*84
    calls=Counter(op for op,z,_ in t.bus1379 if area+r['first']*84-1<=z<=t.seals[2])
    class Captured:
        def __init__(self,*args):
            self.uc,self.symbols,self.trace=t.uc,t.symbols,t.trace
        def restart(self,stream):assert stream is seq
        def play_frame(self,i):return len(t.seals)==3
    with patch.object(sink,'RTL',RTL),patch.object(flow.consumer,'Trial',Captured):
        timed=flow.timed(root,seq,out,rows,flow.overhead(root,mode)/84,0,round(r['first']),mode)
    obj=detail([q.split() for q in (out/'events').read_text().splitlines()])
    obj.update({k:timed[k] for k in ('vb','line','seal_head','ack_interval_ms','preseal','dma')})
    obj.update(reordered=r['output']!=old['output'],e0=calls[224],e8=calls[232],seal_us=r['seal'])
    final.write_text(json.dumps(obj,indent=2))
    print(name,key,obj['vb'],obj['e0'],obj['e8'],round(obj['ack_interval_ms'],3),flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(measure,product(sys.argv[1].split(','),sys.argv[2].split(','),sys.argv[3:])))
