# SPDX-License-Identifier: MIT
"""Pair exact D1 and grant inputs. The consumer pass measures DMA from 65816 events."""
from arm_fps1384 import OUT,BASE,REPO
from feedback_fps1384 import inputs, pin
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
            data=collect(name,ends,ready=(7000,14000,32000,34000),feedback=feedback)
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
if __name__=='__main__':
    display(sys.argv[1].split(','),{'case':list(map(int,sys.argv[3:]))},bool(int(sys.argv[2])))
