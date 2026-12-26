# SPDX-License-Identifier: MIT
"""Pair exact D1 and grant inputs. The consumer pass measures DMA from 65816 events."""
from arm_fps1383 import OUT,BASE,REPO
from feedback_fps1383 import inputs, pin
from equal_fps1380 import capture
from statistics import mean
import re,json,sys
def read(path):return json.loads(path.read_bytes())
def averages(rows):
    return {k:round(mean(v[k] for v in rows),5) for k in rows[0]}
def signals(folder):
    events=[line.split() for line in (folder/'events').read_text().splitlines()]
    last=next(int(q[1]) for q in events if q[0]=='final' and q[3]=='2')
    e=[(q[0],*map(int,q[1:])) for q in events if int(q[1])>last]
    head=next(q[1] for q in e if q[0]=='head' and q[4]==3)
    d=[q for q in e if q[0]=='start']
    z=[q for q in e if q[0]=='enddma']
    pub=next(q[1] for q in e if q[0]=='publish')
    ack=next(q[1] for q in e if q[0]=='final')
    assert d and head<pub<ack and z[-1][1]<pub
    assert all(a[3]==b[3] and a[1]<b[1] for a,b in zip(d,z,strict=True))
    post=[(a,b) for a,b in zip(d,z) if a[1]>=head]
    assert post
    return dict(before=sum(a[4] for a in d if a[1]<head),remaining=sum(a[4] for a,b in post),
        setup_wait_ms=(post[0][0][1]-head)/21477.27,dma_ms=sum(b[1]-a[1] for a,b in post)/21477.27,
        head_ack_ms=(ack-head)/21477.27,ack_ms=(ack-last)/21477.27,pub_ms=(pub-last)/21477.27)
def collect(name,ends,ready=(0,8000,10000,14000),feedback=False):
    rows={}
    for end in ends:
        for mode in ('debug','release'):
            for at in ready:
                key=f'{mode}-{end}-16000-{at}'
                root=BASE if name=='map15' else OUT/name
                results=OUT/name if end in pin.groups else root
                path=results/'timed'/key
                assert (path/'result.json').stat().st_mtime>=(root/mode/'link/src/obj-nes-100/firmware.stm').stat().st_mtime
                data=read(path/'result.json')
                v=data['intervals']['0']
                seal=data['seal']
                e8=data['stats'].get('e8',0)
                folder=path/'0'
                if feedback:
                    q=read(OUT/'recheck'/name/(key+'.json'))
                    v=q['consumer']
                    folder=OUT/'recheck'/name/key
                    e8=q['e8']
                    seal=q['seal_us']
                metrics=signals(folder)
                assert abs(metrics['ack_ms']-v['ack_interval_ms'])<0.0001 and metrics['before']==v['preseal']
                rows[key]=dict(**metrics,e8=e8,d2_us=data['d2'],ea_us=data['ea'],seal_us=seal,
                   vb=v['vb'],past246=int(v['line']>246),line=v['line'])
    return dict(average=averages(list(rows.values())),points=rows)
def display(names,groups,feedback=False):
    report={}
    for name in names:
        for label,ends in groups.items():
            data=collect(name,ends,ready=(8000,10000) if feedback else (0,8000,10000,14000),feedback=feedback)
            report.setdefault(name,{})[label]=data
            a=data['average']
            print(name,label,len(data['points']),*[round(a[k],3) for k in ['d2_us','seal_us','remaining','setup_wait_ms','head_ack_ms','pub_ms','ack_ms','e8','past246']])
    return report
def equality(name):
    result={}
    for end in pin.groups:
        seq,_,_=inputs(end)
        v=result[end]={}
        for n in ('debug','release','base'):
            v[n]=capture(BASE if n=='base' else OUT/name,'debug' if n=='base' else n,seq)
        assert v['debug']==v['release']
        assert [x['digest'] for x in v['debug']]==[x['digest'] for x in v['base']]
    return result
def blank():
    prior=OUT.parent/'nes-window1377'
    mask=[r for r in read(prior/'capture/mask.json') if 846<=r[0]<=848]
    assert [(r[0],r[2],r[3]) for r in mask]==[(846,6,23586),(846,0,73902),(848,30,84155)]
    writes=[int(x,16)>>20 for x in (prior/'fit01/bursts.hex').read_text().split()][:4096]
    starts=[k*357368+(7*341+257)*4 for k in range(4)]
    assert len(writes)==4096 and starts[0]<writes[0]<starts[1]<starts[2]<writes[-1]<starts[3]
    log=(OUT.parent/'nes-window1381/lease/late-vsim.log').read_text(errors='replace')
    runs=re.findall(r'SUMMARY lead=(\d+) scene=(\d) phase=(\d) v=1379 starts=2 drops=0 abort=-\d+ restart=(\d+)',log)
    assert sorted(tuple(map(int,x)) for x in runs)==[(lead,s,p,t) for lead,t in [(4097,1440048),(4098,1082680)] for s in range(2) for p in range(2)]
    return dict(ppumask=mask,writes=len(writes),start=writes[0],end=writes[-1],gates=starts,lease=runs)
if __name__=='__main__':
    print(blank()['gates'])
    display(sys.argv[1].split(','),{'case':list(map(int,sys.argv[3:]))},bool(int(sys.argv[2])))
