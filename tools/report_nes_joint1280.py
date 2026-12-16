# SPDX-License-Identifier: MIT
"""Compare identical ARM links and verify packet ownership across pre-SEAL DMA."""
import csv,json,sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from stage_nes_joint1280 import ROOT,PREV
from report_nes_joint1276 import stats,MASTER,ARM_HZ
import report_nes_joint1278 as fit

def audit(folder,rows,part,require_dma=True,extra=()):
    events=list(csv.reader((folder/'cpu.csv').read_text().splitlines()))
    sizes=Counter()
    counts=Counter()
    ends=[]
    prior=Counter()
    moved=Counter()
    final=Counter()
    owner=head=None
    for i,(gen,t,vb,line,op,arg) in enumerate(events):
        g=int(gen)
        r=rows[g-1]
        if op in ('head','ack'):
            assert owner is None
            head=(gen,arg) if op=='head' else None
        if op=='prefix':
            if arg=='enter':
                assert owner is None and head in tuple((gen,k) for k in extra)+((gen,'5'),(gen,'9'))
                owner=head
            else:
                assert arg=='leave' and owner==head and owner
                owner=None
        if op=='dma':
            if int(vb)==r['vb']-1:prior[g]+=int(arg)%65536
            if int(vb)==r['vb']:final[g]+=int(arg)%65536
            if owner:assert events[i-1][4]=='checked'
        if op=='heldDMA':assert events[i+1][4]=='checked' and arg==gen
        if op!='checked':continue
        kind,dst,n,bank,src=map(int,arg.split('/'))
        assert owner==head==(gen,str(kind)) and int(t)<r['seal']
        assert events[i-1]==[gen,t,vb,line,'heldDMA',gen]
        assert events[i+1]==[gen,t,vb,line,'dma',str(24*65536+n)]
        end=events[i+2]
        assert end[4:]==['enddma','24'] and end[0]==gen and end[2]==vb
        assert int(t)<int(end[1])<r['seal'] and 225<=int(line)<=int(end[3])<262
        assert bank in (0,1) and n>0 and n%2==0
        assert all(x//32768==bank for x in (src,dst,src+n-1,dst+n-1))
        sizes[kind]+=n
        counts[kind]+=1
        ends.append(int(end[3]))
        if int(vb)==r['vb']-1:moved[g]+=n
    assert owner is None and (ends or not require_dma)
    targets={r['frame']:dict(previous_bytes=prior[g],previous_held=moved[g],final_bytes=final[g],
                            pub_line=r['pub_line']) for g,r in enumerate(rows,1) if part=='stage' and r['frame'] in (924,959,975)}
    assert all(x['pub_line']<=246 for x in targets.values())
    return dict(dma_count=dict(counts),bytes_by_op=dict(sizes),last_end_line=max(ends,default=None),targets=targets)

def query_cost(folder,s,rows):
    # Same ARM step slice as stats(). This is occupied time, not recoverable time.
    counts=Counter()
    sizes=Counter()
    split=Counter()
    with (folder/'spi.csv').open() as f:
        for g,start,_,op,n,_ in csv.reader(f):
            if int(g)<=3 or op not in ('208','224','232'):continue
            counts[op]+=1
            sizes[op]+=int(n)
            if op=='224':
                r=rows[int(g)-1]
                t=int(start)
                split['before_seal' if t<r['seal'] else 'until_ack' if t<r['ack'] else 'after_ack']+=1
    result={}
    for op,n in counts.items():
        driver=s['driver'][op]
        result[f'{int(op):02X}']=dict(calls=n,wire_B=sizes[op],
                                      driver_ms=round(1000*n*sum(driver[:4])/ARM_HZ,3),
                                      wire_ms=round(8000*sizes[op]/driver[4],3))
    assert sum(split.values())==counts['224']
    repeat=json.loads((folder/'run.json').read_text())['repeated']
    total=same=0
    for op,z in result.items():
        n=repeat[op+('_empty' if op=='D0' else '_same')]
        assert 0<=n<=z['calls']
        z['empty_or_repeat']=n
        # A repeated status can overlap necessary work on the 65816.
        # No assumption that the next response is predictable.
        total+=z['driver_ms']+z['wire_ms']
        same+=n*(z['driver_ms']+z['wire_ms'])/z['calls']
    return dict(by_op=result,E0_by_step=dict(split),total_ms=round(total,3),empty_or_repeat_ms=round(same,3))

def compare(mode,part,lead):
    key=f'{mode}-{part}-{lead}'
    base,ref=stats(PREV/f'B03-{key}')
    result={}
    for name in ('B03','held01','held02'):
        s,rows=(base,ref) if name=='B03' else stats(ROOT/f'{name}-{key}')
        for x,y in zip(rows,ref,strict=True):
            for k in ('frame','ppu','e1','columns','changed','offset'):
                assert x.get(k)==y.get(k),(key,x['frame'],k)
            if x['dma']!=y['dma']:
                assert abs(x['dma']-y['dma'])==1536-48*x['columns']
        z=result[name]={k:s[k] for k in ('vblanks','intervals','last_ack','first_two_lines','late','max_line',
                                         'dma_bytes','arm_driver_wire_ms','ppu_hash')}
        z['ack_gain_ms']=round(1000*(base['last_ack']-s['last_ack'])/MASTER,4)
        if part=='stage':z['fps']=s['fps']
        if name=='held02':
            checked='checked' if part=='stage' else 'titlechecked'
            folder=ROOT/f'{name}-{mode}-{checked}-{lead}'
            assert rows==stats(folder)[1]
            z['held']=audit(folder,rows,part)
            z['misses']=s['misses']
            if part=='stage':
                z['queries']=query_cost(folder,s,rows)
                assert len(z['held']['targets'])==3 and z['vblanks']<base['vblanks'] and z['ack_gain_ms']>0
            print(key,z['vblanks'],z['ack_gain_ms'],z['late'],z['held'])
    return result

def main(path):
    guards=json.loads((ROOT/'guard01/guards.json').read_text())
    assert guards['client']=='held02' and guards['sd']['menu_released']
    assert set(guards['menu'])=={'exit','resume','load','turbo'}
    faults=json.loads((ROOT/'fault01/results.json').read_text())
    assert {k:v[:4] for k,v in faults.items()}==dict(stale='e00a',cross='e00a',omitted='e00a',stop='e40a')
    stops=json.loads((ROOT/'stop01/stop.json').read_text())
    for op in (5,9):
        for after in (0,1):
            row=stops[f'op{op}-{after}']
            assert row['no_publish'] and row['prior_dma']==after and row['ack'].startswith(f'e4{op:02x}')
    with patch.object(fit,'ROOT',ROOT):
        boards={f'held0{i}':fit.timing(f'fit0{i}',f'held0{i}') for i in (1,2)}
    cases={}
    ready=True
    for mode in ('release','debug'):
        check=guards[mode]
        assert check['bad_identity'] and check['firmware']['free']>=0
        assert set(check['guards'])=={'ack','coverage','crc','ineligible','missing_target','stop','token'}
        assert len(check['restarts'])==2 and all(r['no_publish'] and r['cold_map_bytes']==[4096,4096]
                                                  for r in check['restarts'])
        for part in ('stage','title'):
            for lead in (24,6):
                cases[f'{mode}-{part}-{lead}']=case=compare(mode,part,lead)
                z=case['held02']
                ready &= not z['late'] and max(z['first_two_lines'])<=246
                if part=='stage':ready &= z['fps']>=40 and z['vblanks']<=102
    report=dict(scope='1279 B03 Thumb 3 CPI, timed SPI, periodic ROM grants, separate Mesen title and stage traces',
                selected='held02',boards=boards,guards=guards,held_stops=stops,faults=faults,cases=cases,
                passes_speed_and_lines=ready)
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
