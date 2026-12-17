# SPDX-License-Identifier: MIT
"""Reconcile wire samples with consumer events. A busy reply does not imply recoverable latency."""
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import csv,json,sys
from stage_nes_joint1281 import ROOT,BASE
from report_nes_joint1276 import MASTER,stats
from report_nes_joint1280 import query_cost,audit
import report_nes_joint1278 as fit

def ms(t):return round(1000*t/MASTER,4)

def split(folder,s,rows):
    # Same 68 ARM calls as stats. Observations are at SPI start for
    # queries, end for E1/E9, and at the 65816 write for ACK.
    queries=query_cost(folder,s,rows)
    previous={}
    counts=Counter()
    polls={}
    histories={}
    for g,t,op,arg in csv.reader((folder/'responses.csv').open()):
        g,t,op=map(int,(g,t,op))
        if g<=3:continue
        row=rows[g-1]
        if op==208:
            if t<int(arg):counts['D0_before_ready']+=1
            continue
        data=bytes.fromhex(arg)
        if op==224 and t>=row['ack']:
            assert data[7:9]==bytes([1,3])
            polls.setdefault(g,t-row['ack'])
        if op in (224,232):
            k=(g,op)
            if previous.get(k)==arg:
                if op==224:
                    counts['E0_in_seal' if t>=row['seal'] else
                           'E0_pending' if data[2]&1 else 'E0_empty']+=1
                else:counts['E8_busy' if data[3]==0 and data[6]==0 else 'E8_other']+=1
            previous[k]=arg
        if g==43:histories.setdefault(op,[]).append((t,data))
    for name in ('D0','E0','E8'):
        assert sum(n for k,n in counts.items() if k.startswith(name))==queries['by_op'][name]['empty_or_repeat']
    assert len(polls)==68
    # Disjoint SPI occupancy strictly between the 65816 ACK and the
    # first ARM E0 snapshot seeing it. Include a D1 crossing that ACK.
    waits=Counter()
    input_generations=set()
    for gen,start,end,op,n,kind in csv.reader((folder/'spi.csv').open()):
        g=int(gen)
        if g<=3:continue
        a=rows[g-1]['ack']
        overlap=min(int(end),a+polls[g])-max(int(start),a)
        if overlap<=0:continue
        if op in ('209','210','211'):input_generations.add(g)
        waits[f'{int(op):02X}']+=overlap
    waits['driver_and_code']=sum(polls.values())-sum(waits.values())
    assert waits['driver_and_code']>=0
    queries.update(post_ack_ms={k:ms(v) for k,v in waits.items()},
                   with_input=len(input_generations),
                   no_input_lag_ms=ms(sum(t for g,t in polls.items() if g not in input_generations)),
                   seal_to_ack_ms=ms(sum(r['ack']-r['seal'] for r in rows[3:])))
    queries.update(classification=dict(counts),ack_to_first_E0_ms=ms(sum(polls.values())))
    r=rows[42]
    prev=rows[41]['pub']
    m=[(t,int.from_bytes(b[10:12],'little'),int.from_bytes(b[12:14],'little')) for t,b in histories[225]
       if b[:2]==b'\x02\x02' and int.from_bytes(b[10:12],'little')>=2048]
    assert [(a,n) for t,a,n in m]==[(2048+192*i,192) for i in range(8)]
    head=[]
    ack=[]
    transfers=[]
    for g,t,vb,line,k,arg in csv.reader((folder/'cpu.csv').open()):
        if g!='43':continue
        if k=='head':head.append(int(t))
        if k=='ack':ack.append(int(t))
        if k=='dma' and int(arg)==24*65536+1536:transfers.append([int(t),int(vb),int(line)])
        if k=='enddma' and transfers and len(transfers[-1])==3:
            assert int(vb)==transfers[-1][1] and arg=='24'
            transfers[-1].extend([int(t),int(line)])
    assert len(head)==len(ack)==len(histories[225]) and len(transfers)==1
    start,vb,line,end,last=transfers[0]
    for t,_,_ in m:
        i=next(i for i,x in enumerate(histories[225]) if x[0]==t)
        assert t<=head[i]<ack[i]<start
    busy=[t for t,b in histories[232] if not b[3] and not b[6] and t<m[0][0]]
    plan=histories[233]
    tile=[t for t,b in histories[225] if b[0]==7]
    credit=next(t for t,b in histories[232] if t>plan[0][0] and b[3]&1)
    queries['page947']=dict(E9_ms=[ms(t-prev) for t,b in plan],tile_E1_ms=[ms(t-prev) for t in tile],
        next_E8_credit_ms=ms(credit-prev),first_E9_ms=ms(histories[233][0][0]-prev),busy_before_page=len(busy),
        first_192_ms=ms(m[0][0]-prev),last_192_ms=ms(m[-1][0]-prev),last_receipt_ms=ms(ack[i]-prev),
        last_E9_ms=ms(histories[233][-1][0]-prev),seal_ms=ms(r['seal']-prev),
        start_ms=ms(start-prev),start_line=line,end_line=last,relative_vb=vb-r['vb'],
        interval=r['vb']-rows[41]['vb'],publish_line=r['pub_line'],ack_ms=ms(r['ack']-prev))
    return queries


def compare(mode,part,lead,clock=True):
    key=f'{mode}-{part}{"dwt2" if clock else ""}-{lead}'
    result={}
    for trial in ('base','credit+page02'):
        folder=ROOT/f'{trial}-{key}'
        s,rows=stats(folder)
        assert (s['mode'],s['lead'],s['title'])==(mode,lead,part=='title')
        if trial=='base':
            base,ref=s,rows
            if not clock:
                tag='titlechecked' if s['title'] else 'checked'
                assert ref==stats(BASE/f'held02-{mode}-{tag}-{lead}')[1]
        assert s['rom_reads']==base['rom_reads']
        for r,b in zip(rows,ref,strict=True):
            for k in ('frame','ppu','columns','changed','offset','e1'):
                assert r.get(k)==b.get(k),(key,r['frame'],k)
        z=result[trial]={k:s[k] for k in ('vblanks','intervals','last_ack','first_two_lines','late',
            'max_line','misses','arm_driver_wire_ms','dma_bytes','ppu_hash','rom_reads')}
        z['ack_gain_ms']=ms(base['last_ack']-s['last_ack'])
        z['held']=audit(folder,rows,'ownership',require_dma=not s['title'])
        if not s['title']:
            z['fps']=s['fps']
            z['queries']=split(folder,s,rows)
        if not s['title']:
            z['published_lines']={r['frame']:r['pub_line'] for r in rows if r['frame'] in (906,924,947,959,975)}
        print(key,trial,z['vblanks'],z['ack_gain_ms'],z['late'])
    return result

def controls():
    # Keep all paired release screenings, including rejected schedules.
    results={}
    for d in sorted(ROOT.glob('*+page0?-release-*-24')):
        if not d.name.endswith('dwt2-24'):continue
        name=d.name.split('-release-')[0]
        scene=d.name.split('-')[2]
        out=results.setdefault(name,{})[scene[:-4]]=[]
        for lead in (24,6):
            folder=ROOT/f'{name}-release-{scene}-{lead}'
            r=json.loads((folder/'run.json').read_text())
            rows=r['frames']
            ref=json.loads((ROOT/f'base-release-{scene}-{lead}/run.json').read_text())['frames']
            assert [x['ppu'] for x in rows]==[x['ppu'] for x in ref],name
            out.append(dict(vb=rows[-1]['vb']-rows[0 if r['title'] else 2]['vb'],
                last_ack=rows[-1]['ack'],over246=sum(x['pub_line']>246 for x in rows),
                repeats=r['repeated']))
    return results

def main(path):
    guards=json.loads((ROOT/'creditguard/guards.json').read_text())
    assert guards['client']=='page02' and guards['sd']['menu_released']
    assert set(guards['menu'])=={'exit','resume','load','turbo'}
    faults=json.loads((ROOT/'creditfault2/results.json').read_text())
    assert {k:v[:4] for k,v in faults.items()}==dict(stale='e00a',cross='e00a',omitted='e00a',stop='e40a')
    stops=json.loads((ROOT/'creditstop2/stop.json').read_text())
    for op in (5,9):
        for after in (0,1):
            row=stops[f'op{op}-{after}']
            assert row['no_publish'] and row['prior_dma']==after and row['ack'].startswith(f'e4{op:02x}')
    with patch.object(fit,'ROOT',ROOT):
        boards={f'page0{i}':fit.timing(f'fit0{i}',f'page0{i}') for i in (1,2)}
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
                z=case['credit+page02']
                ready &= not z['late'] and max(z['first_two_lines'])<=246 and z['ack_gain_ms']>=0
                if part=='stage':
                    ready &= z['fps']>=40 and z['fps']>case['base']['fps'] and z['vblanks']<=102
                    if mode=='release':
                        prev=case['base']['queries']
                        cur=z['queries']
                        assert cur['page947']['start_ms']<prev['page947']['start_ms']
                        assert all(cur['by_op'][k]['empty_or_repeat']<v['empty_or_repeat']
                                   for k,v in prev['by_op'].items())
    from run_nes_joint1276 import PERIOD
    idle=list(csv.reader((ROOT/'idle01/cpu.csv').read_text().splitlines()))
    at=next(i for i,x in enumerate(idle) if x[4]=='stop')
    assert idle[at-1][4:]==['head','10'] and idle[at][0]=='6'
    assert all(x[4] in ('stop','map') for x in idle[at:])
    elapsed=int(idle[-1][1])-int(idle[at][1])
    assert elapsed>=2*PERIOD
    active=json.loads((ROOT/'creditguarddwt3/guards.json').read_text())
    assert active==guards
    off={f'{p}-{i}':compare('release',p,i,False) for p in ('stage','title') for i in (24,6)}
    report=dict(scope='Thumb 3 CPI with cycle counter, timed SPI, periodic ROM grants, separate Mesen title and stage',
                candidate='credit+page02',repeated_guards_with_counter=True,boards=boards,guards=guards,held_stops=stops,faults=faults,cases=cases,
                preclaim_quiet_ms=ms(elapsed),controls=controls(),original_counter_off=off,passes_speed_and_lines=ready)
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
