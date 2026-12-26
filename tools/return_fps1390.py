# SPDX-License-Identifier: MIT
"""Apply recorded final receipts to the same linked ARM timeline once.
Only the final barrier is re-timed. Credit returns before SEAL remain modeled.
"""
from replay_fps1390 import OUT,BASE,LAST,prev,scene,flow,patch,json,sys,ProcessPoolExecutor
def job(path):
    name=path.parents[1].name
    end,ready,mode=path.parent.name.removesuffix('-dirty').rsplit('-',2)
    fw={'base':BASE,'all':LAST/'arm04'}.get(name,OUT/name)
    row=json.loads(path.read_bytes())
    deadline=round(84000*row['consumer']['ack_interval_ms'])
    class Feedback(prev.Timestamp):
        def transfer(self,u,pc,size,user):
            super().transfer(u,pc,size,user)
            if len(self.seals)==3 and self.now==self.seals[2]:
                self.until=self.seals[1]+self.lag*84+deadline
                assert self.until>self.now
    seq,slots,d=scene(int(end))
    with patch.object(flow,'Track',Feedback),patch.object(flow,'ClockPeer',prev.Probe):
        check,_,t=flow.run(fw,mode,seq,16000,int(ready),slots,d)
    for key in ('seal','output','d2','first'):assert check[key]==row[key],key
    edges=[(a,b) for op,a,b,_ in t.edges if op==224 and a>=t.seals[2]]
    assert edges[-1][0]>=t.until and all(a<t.until for a,b in edges[:-1])
    actual=dict(e0=len(edges),wire_ms=round(sum(b-a for a,b in edges)/84000,4),
                hold_ms=round((t.until-t.seals[2])/84000,4),
                observe_us=round((edges[-1][0]-t.until)/84,3))
    print(name,path.parent.name,actual,flush=True)
    path.with_name('receipt.json').write_text(json.dumps(actual,indent=2))
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job,[p for p in (OUT/'timing').glob('*/*/row.json')
                           if p.parents[1].name in ('base','all','rx','palette','oam','arm05') and not (p.parent.name.startswith('1646-') and not p.parent.name.endswith('-dirty')) and not p.with_name('receipt.json').exists()]))
