# SPDX-License-Identifier: MIT
"""Instrument E9 -> modeled tile ready -> checked E8 -> op7, then actual 65816 service."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from unittest.mock import patch
from arm_fps1382 import OUT, LAST
import flow_fps1380 as flow

class Probe(flow.ClockPeer):
    def __init__(self,*args):
        super().__init__(*args)
        self.samples={}
        self.e8={}
    def exchange(self,tx,t):
        rx=super().exchange(tx,t)
        g=self.active_gen
        if tx[0]==233:
            for kind,off,size,token in self.jobs:
                self.samples[g,token]=dict(issued=self.now,ready=self.ready[token],
                                           size=size,kind=kind,offset=off)
        if tx[0]==232:
            hits=self.e8.setdefault(g,dict(valid=0,repeat=0,busy=0,empty=0,wire=0))
            hits['wire']+=self.cost
            if rx[6]:
                token=int.from_bytes(rx[14:18],'little')
                v=self.samples[g,token]
                assert self.start>=v['ready']
                hits['repeat' if 'first' in v else 'valid']+=1
                v.setdefault('first',self.start)
            else:hits['busy' if self.jobs else 'empty']+=1
        if tx[0]==225 and tx[1]==7:
            v=self.samples[g,int.from_bytes(tx[17:21],'little')]
            assert 'submit' not in v and v['first']<self.now
            v.update(submit=self.now,seq=self.sent)
        return rx

def input_data(end):
    orig=flow.ref.far.state
    def state(key):
        if (flow.OUT/'capture'/(key+'.trace')).exists():
            return flow.capture_fps1380.state(key)
        return orig(key)
    with patch.object(flow.ref.far,'state',state):
        seq,_,delays=flow.frames(abs(end),end<0)
    slots=flow.schedule(flow.OUT.parent/'nes-window1375/fit03/wide1',
                        'u1470' if abs(end)<2000 else 'u3000')[1]
    return seq,slots,delays

def job(args):
    trial,mode,end,ready=args
    root=(LAST if trial in ('both','early','short','burst') else OUT)/trial
    name=f'{mode}-{end}-16000-{ready}'
    folder=root/'timed'/name
    original=flow.run
    def collect(*a):
        r,rows,t=original(*a)
        peer=t.peer
        samples=[v for (g,_),v in peer.samples.items() if g==3]
        assert len(samples)==peer.e8[3]['valid']==sum(x[2]==7 for x in rows)
        assert peer.stats['e8']==sum(n for k,n in peer.e8[3].items() if k!='wire')
        result.update(tiles=samples,queries=peer.e8[3],trace=r['output'],rom=peer.stats['rom'],
                      grant_wait=peer.stats['wait'],grant_reply=peer.stats['reply'])
        return r,rows,t
    result={}
    with patch.object(flow,'run',collect),patch.object(flow,'ClockPeer',Probe):
        if root.parent==LAST:
            # Existing trials remain immutable. Re-run only the ARM part.
            seq,slots,delays=input_data(end)
            collect(root,mode,seq,16000,ready,slots,delays)
        else:flow.main(root,mode,end,16000,ready,0)
    old=json.loads((folder/'result.json').read_bytes())
    assert old['output']==result['trace']
    events=[s.split() for s in (folder/'0/events').read_text().splitlines()]
    for v in result['tiles']:
        stamps=[int(q[1]) for q in events if q[0] in ('head','retire') and int(q[3])==v['seq'] and q[4]=='7']
        assert len(stamps)==2 and stamps[1]>stamps[0],(stamps,v)
        v['service']=stamps[1]-stamps[0]
    path=OUT/'stats'/trial
    path.mkdir(parents=True,exist_ok=True)
    (path/(name+'.json')).write_text(json.dumps(result,indent=2))
    print(trial,name,len(result['tiles']),result['queries'],flush=True)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(job,product(sys.argv[1].split(','),sys.argv[2:] or ['debug','release'],
                                  (2910,2970,-2970,3000,1470,-1470),(0,8000,10000,14000))))
