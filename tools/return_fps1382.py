# SPDX-License-Identifier: MIT
"""Use previously observed head-to-retire durations as a queue sensitivity test."""
from sweep_fps1382 import Probe, flow, OUT, LAST, patch, product, json, sys, input_data
from collections import Counter

def feedback(trial,mode,end,ready,display=False,*,fw=None,results=None):
    root=fw or (LAST if trial in ('both','early','short','burst') else OUT)/trial
    name=f'{mode}-{end}-16000-{ready}'
    folder=(results or root)/'timed'/name
    events=[q.split() for q in (folder/'0/events').read_text().splitlines()]
    heads={int(q[3]):(int(q[1]),int(q[4])) for q in events if q[0]=='head' and q[-1]=='3'}
    spans={int(q[3]):int(q[1])-heads[int(q[3])][0] for q in events if q[0]=='retire' and q[-1]=='3'}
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
                assert heads[self.sent][1]==tx[1]
                if tx[1]!=3:
                    self.last_due=max(self.now,self.last_due)+round(spans[self.sent]*22/21.47727)
                    self.pending[-1]=(self.last_due,self.pending[-1][1])
            return rx
    seq,slots,delays=input_data(end)
    with patch.object(flow,'ClockPeer',Service):
        r,rows,t=flow.run(root,mode,seq,16000,ready,slots,delays)
    data=json.loads((folder/'result.json').read_bytes())
    assert r['output']==data['output']
    at=t.seals[1]+16000*84
    calls=Counter(op for op,z,_ in t.bus1379 if at+r['first']*84-1<=z<=t.seals[2])
    q=t.peer.e8[3]
    tiles=[v for (g,_),v in t.peer.samples.items() if g==3]
    assert len(tiles)==q['valid']
    v=dict(queries=q,e0=calls[224],e8=calls[232],e9=calls[233],seal_us=r['seal'],
           first_to_seal_us=round(r['seal']-r['first'],2),
           tile_ready_us=round((tiles[-1]['ready']-tiles[0]['issued'])/22,3),
           last_submit_us=round((tiles[-1]['submit']-tiles[0]['issued'])/22,3),
           service_us=round(sum(spans[v['seq']] for v in tiles)/21.47727,3),
           wait_grant_us=round(t.peer.stats['wait']/22,3),
           ready_poll_us=round(sum(v['first']-v['ready'] for v in tiles)/22/len(tiles),3),
           spi_cost_us=round((calls[224]+calls[232])*(flow.overhead(root,mode)/84+160/5.25),3))
    out=OUT/('recheck' if display else 'returns')/trial
    out.mkdir(parents=True,exist_ok=True)
    if display:
        # Re-time only after generation 2. No feedback from this second
        # consumption pass goes back into the original cost calibration.
        class Captured:
            def __init__(self,*args):
                self.uc,self.symbols,self.trace=t.uc,t.symbols,t.trace
            def restart(self,stream):assert stream is seq
            def play_frame(self,i):return len(t.seals)==3
        with patch.object(flow.consumer,'Trial',Captured):
            timed=flow.timed(root,seq,out/name,rows,flow.overhead(root,mode)/84,0,round(r['first']),mode)
        v['consumer']={k:timed[k] for k in ('vb','line','ack_interval_ms','seal_head','preseal')}
        assert {k:val for k,val in v.items() if k!='consumer'}==json.loads((OUT/'returns'/trial/(name+'.json')).read_bytes())
    (out/(name+'.json')).write_text(json.dumps(v,indent=2))
    print(trial,name,v,flush=True)

if __name__=='__main__':
    for args in product(sys.argv[1].split(','),['debug','release'],(2910,2970),(8000,10000)):
        feedback(*args,display='--display' in sys.argv)
