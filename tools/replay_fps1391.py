# SPDX-License-Identifier: MIT
"""Replay identical inputs with one change per link. Separate polling from 65816 service."""
from prepare_fps1391 import OUT,BASE,LAST
import replay_fps1389 as prev, capture_fps1390 as cap
from replay_fps1389 import flow,patch,json,sys
from feedback_fps1384 import inputs
from concurrent.futures import ProcessPoolExecutor
from itertools import product

class Timed(prev.Timestamp):
    def transfer(self,u,pc,size,user):
        super().transfer(u,pc,size,user)
        if len(self.seals)==3 and self.now==self.seals[2]:
            # Fixed hold tests the cost of repeated E0, independent of consumer speed.
            self.until=self.now+16000*84

from replay_fps1390 import scene as oldscene
import capture_fps1391
def scene(end):
    if end in (1825,1827):
        nums=(end-4,end-2,end)
        with patch.object(prev,'NOW',OUT),patch.object(prev,'capture_fps1389',capture_fps1391):
            seq,slots,d,dirty,*_=prev.source(OUT/'bus',nums)
            assert dirty==[[],[]]
    elif end==2319:
        seq,slots,d,dirty,*_=prev.source(prev.NOW/'bus',(2313,2315,2319))
    else:return oldscene(end)
    return prev.narrow(seq,dirty),slots,d[-1]

def run(args):
    name,mode,pair=args
    end,ready=map(int,pair.split('/'))
    fw=BASE if name=='base' else OUT/name
    seq,slots,d=scene(end)
    folder=OUT/'timing'/name/f'{end}-{ready}-{mode}'
    file=folder/'row.json'
    if end==1646:folder=folder.with_name(folder.name+'-dirty');file=folder/'row.json'
    if file.exists():return
    original=flow.run
    def observed(*args):
        r,times,t=original(*args)
        e=t.edges
        origin=t.seals[1]+t.lag*84
        r['e9_us']=[round((b-origin)/84,3) for op,a,b,n in e if op==233 and b>origin]
        r['prior_end_us']=round((max(b for op,a,b,n in e if op==233 and b<=t.seals[1])-origin)/84,3)
        a=[i for i,q in enumerate(e) if q[0]==225][-len(times)]
        r['wire']=sum(q[4] for q in times)
        r['pre_e0']=sum(op==224 and b<t.seals[2] for op,_,b,_ in e[a:])
        tail=[(b,c) for op,b,c,_ in e if op==224 and b>=t.seals[2]]
        assert tail and tail[-1][0]>=t.until
        r['post_e0']=len(tail)
        r['post_e0_ms']=round(sum(c-b for b,c in tail)/84000,4)
        r['observe_us']=round((tail[-1][1]-t.until)/84,3)
        return r,times,t
    with patch.object(prev,'Timestamp',Timed),patch.object(flow,'run',observed):
        row=prev.measure(fw,mode,seq,slots,d,ready,folder)
    events=[q.split() for q in (folder/'events').read_text().splitlines()]
    heads={v[3]:int(v[1]) for v in events if v[0]=='head' and v[-1]=='3'}
    ops=row['service']={}
    for v in events:
        if v[0]=='retire' and v[-1]=='3':
            op='.'.join(v[4:6])
            ops.setdefault(op,[]).append(round((int(v[1])-heads[v[3]])/21477.27,4))
    assert len(heads)==sum(map(len,ops.values()))
    c=row['consumer']
    print(name,mode,pair,row['wire'],row['poll'],row['post_e0'],row['d2'],row['seal'],c['seal_head'],c['vb'],c['line'],c['ack_interval_ms'],ops.get('9.4'),flush=True)
    file.write_text(json.dumps(row,indent=2))
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(run,product(sys.argv[1].split(','),sys.argv[2].split(','),sys.argv[3:])))
