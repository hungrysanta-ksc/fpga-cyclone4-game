# SPDX-License-Identifier: MIT
"""Controlled 1KiB vs 128B damage, fixed producer timings and both VRAM banks."""
from feedback_fps1384 import inputs,pin,flow
from prepare_fps1386 import BASE,OUT,LAST
from unittest.mock import patch
import banks_fps1378 as bank
from sweep_fps1382 import Probe
import sys,json

def replay(root,end):
    seq,slots,delays=inputs(end)
    fn=pin.groups.get(end,(1466,1468,1470))
    keys=['u'+str(i) for i in fn]
    parts=pin.parts if end>0 else flow.parts
    def pattern(k):
        state=pin.saved if end>0 else flow.capture_fps1380.state if (flow.OUT/'capture'/(k+'.trace')).exists() else flow.ref.far.state
        return state(k)[784:4880]
    writes=json.loads((LAST/'capture/writes.json').read_bytes())
    groups=[{a>>7 for f,a,*_ in writes if x<=f<y} for x,y in zip(fn,fn[1:])]
    for a,b,gs in zip(keys,keys[1:],groups):
        assert {i>>7 for i,(x,y) in enumerate(zip(pattern(a),pattern(b))) if x!=y}==gs
    def encode(fine,full):
        stream=[]
        for i,q in enumerate(seq):
            h=bytearray(q[0])
            val=int.from_bytes(h[4:12],'big')
            assert val>>48==0x2234
            gs=groups[i-1] if i else set()
            if full or not i:flags=0
            elif fine and len(gs)==1:flags=(1<<48)|(next(iter(gs))<<4)
            else:
                flags=(255^sum(17<<p for p in {g>>3 for g in gs}))<<4|int(not gs)<<3
                assert val&4088==flags
            h[4:12]=((val&~4088)|flags).to_bytes(8,'big')
            stream.append([bytes(h),*q[1:]])
        return stream
    result=dict(groups=list(map(sorted,groups)),keys=keys)
    for trial in ('full','page','fine'):
        stream=encode(trial=='fine',trial=='full')
        fw=BASE if trial=='page' else root
        with patch.object(bank,'pattern',pattern),patch.object(bank,'part',parts),patch.object(bank,'make',lambda *a:stream):
            rows=list(bank.compare_bank(fw,'debug',keys,[]))
            for v in rows:v['bg']=(v['tile_bytes']-32*v['obj'])//16
            result[trial]=dict(rows=rows,bus=[])
        assert [x['visible'] for x in rows]==[x['visible'] for x in result['full']['rows']]
        print(end,trial,[(x['bg'],x['obj']) for x in rows],flush=True)
        if trial=='full':continue
        for mode in ('debug','release'):
            for ready in (7000,14000):
                with patch.object(flow,'ClockPeer',Probe):
                    r,times,t=flow.run(fw,mode,stream,16000,ready,slots,delays)
                r['queries']=t.peer.e8[3]
                assert sum(v for k,v in r['queries'].items() if k!='wire')==r['stats']['e8']
                assert r['queries']['valid']==sum(x[2]==7 for x in times)
                class Captured:
                    def __init__(self,*args):
                        self.uc=t.uc;self.symbols=t.symbols;self.trace=t.trace
                    def restart(self,stream_in):assert stream_in is stream
                    def play_frame(self,i):return len(t.seals)==3
                dest=root/'consumer'/f'{trial}-{end}-{mode}-{ready}'
                with patch.object(flow.consumer,'Trial',Captured):
                    v=flow.timed(fw,stream,dest,times,flow.overhead(fw,mode)/84,0,round(r['first']),mode)
                r['display']={k:v[k] for k in ('vb','line','pub','seal_head','ack_interval_ms','preseal')}
                r.update(mode=mode,ready=ready,total_e8=sum(op==232 for op,at,g in t.bus1379))
                result[trial]['bus'].append(r)
                print(mode,ready,r['total_e8'],r['stats'].get('e8'),r['seal'],r['queries'],r['display']['vb'],flush=True)
    return result

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for end in map(int,sys.argv[2:]):
        (root/f'replay{end}.json').write_text(json.dumps(replay(root,end),indent=2))
