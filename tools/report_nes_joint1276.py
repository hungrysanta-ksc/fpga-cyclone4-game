# SPDX-License-Identifier: MIT
"""Compare publication-to-publication, not emulator frame count or ARM loop rate."""
from run_nes_joint1276 import BASE, MASTER, ARM_HZ, BOARD, D1, OLD, OUT, json, csv, sha256
from collections import Counter
from pathlib import Path
import sys

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def stats(directory):
    run=json.loads((directory/'run.json').read_text())
    rows=run.pop('frames')
    assert len(rows)==(21 if run['title'] else 71)
    assert all(r['seal']<r['last_dma']<r['pub']<r['ack']<r['ea'] for r in rows)
    assert all(a['vb']<b['vb'] and a['ea']<b['pub'] for a,b in zip(rows,rows[1:]))
    assert all(225<=r['pub_line']<262 for r in rows)
    a=rows if run['title'] else rows[2:]
    b=a[1:]
    times=a[-1]['pub']-a[0]['pub']
    intervals=Counter(y['vb']-x['vb'] for x,y in zip(a,b))
    n=sum(k*v for k,v in intervals.items())
    assert n==a[-1]['vb']-a[0]['vb']
    calls=Counter()
    sizes=Counter()
    # Bound the CPU/SPI accounting slice by completed ARM step calls. It
    # includes any prefetch inside those steps, not only packets of that generation.
    with (directory/'spi.csv').open() as fp:
        last=0
        for g,s,e,op,size,kind in csv.reader(fp):
            assert int(s)>last
            last=int(e)
            if int(g)<=len(rows)-len(b):continue
            calls[op]+=1
            sizes[op]+=int(size)
    driver=run['driver']
    overhead=sum(v*sum((driver[k] if k in driver else driver['208' if int(k)<224 else '225'])[:4]) for k,v in calls.items())
    body=sum(x['ins'] for x in b)
    actual=1000*(b[-1]['ea']-a[0]['ea'])/MASTER
    estimates=[1000*body*3/ARM_HZ,1000*overhead/ARM_HZ,sum(1000*n*8/((driver.get(k,[])[4:5] or [2625000])[0]) for k,n in sizes.items())]
    assert abs(sum(estimates)-actual)<1.0,(actual,estimates)
    bus=list(csv.reader((directory/'cpu.csv').read_text().splitlines()))
    late=[i for i,r in enumerate(a) if r['pub_line']>246]
    misses=[]
    for i in late:
        r=a[i]
        gen=i+len(rows)-len(a)+1
        events=[e for e in bus if int(e[0])==gen]
        head=next(e for e in events if e[4:]==['head','3'])
        final=[e for e in events if int(e[2])==r['vb'] and e[4]=='dma']
        last=next(e for e in events if int(e[1])==r['last_dma'] and e[4]=='enddma')
        misses.append(dict(frame=gen if run['title'] else gen+904,seal_head_line=int(head[3]),
            vb_since_head=r['vb']-int(head[2]),first_line=int(final[0][3]),last_line=int(last[3]),
            last_port=int(last[5]),pub_line=r['pub_line'],publish_dma=sum(int(e[5])%65536 for e in final)))
    summary=dict(misses=misses,instructions=body,wire_bytes=sum(sizes.values()),transfers=sum(calls.values()),
        byte_by_op={f'{int(k):02X}':v for k,v in sizes.items()},
        poll_bytes=sum(sizes[str(k)] for k in (208,224,232)),
        arm_driver_wire_ms=[round(x,3) for x in estimates],dma_bytes=sum(x['dma'] for x in b),
        vblanks=n,intervals=dict(intervals),last_ack=a[-1]['ack'],max_line=max(r['pub_line'] for r in a),
        late=[i+1 if run['title'] else i+907 for i in late],fast=sum(r['fast'] for r in a),
        ppu_hash=sha256(bytes.fromhex(''.join(r['ppu'] for r in rows))).hexdigest(),
        first_two_lines=[r['pub_line'] for r in rows[:2]],**run)
    if not run['title']:
        summary['fps']=round(len(b)*MASTER/times,4)
    return summary,rows

def pair(group,lead):
    runs=[stats(BASE/f'{group}-{v}-{lead}') for v in (1160,1275)]
    (before,x),(after,y)=runs
    assert before['version']==1160 and after['version']==1275
    assert before['mode']==after['mode'] and before['lead']==after['lead']==lead
    assert before['free']==after['free']==group.startswith('free')
    assert before['title']==after['title']==group.startswith('title')
    for k in ('dma_bytes','rom_reads','packets'):
        assert before[k]==after[k]
    for i,j in zip(x,y):
        assert i['dma']==j['dma'] and i['e1']==j['e1']
    diffs=[[i+1,b['ppu'],c['ppu']] for i,(b,c) in enumerate(zip(x,y)) if b['ppu']!=c['ppu']]
    saving=before['last_ack']-after['last_ack']
    intervals=before['vblanks']-after['vblanks']
    ix=0 if before['title'] else 2
    changes=Counter((c['vb']-d['vb'])-(a['vb']-b['vb'])
                    for a,b,c,d in zip(x[ix+1:],x[ix:],y[ix+1:],y[ix:]))
    assert sum(n*v for n,v in changes.items())==-intervals
    return dict(before=before,after=after,ppu_mismatch=diffs,interval_changes=dict(changes),
        saved_vblanks=intervals,saved_ack_ticks=saving,saved_ack_ms=round(1000*saving/MASTER,4),
        gate=not diffs and not after['title'] and not after['free'] and not after['late']
            and max(after['first_two_lines'])<=246 and after['vblanks']<=102 and intervals>0 and saving>0)

def main(guard,output):
    safeguards=json.loads((BASE/guard/'guards.json').read_text())
    result=dict(guards=safeguards,versions={},sink=digest(BOARD/'sink-program.hex'),d1=digest(D1),
        assumptions=dict(master=MASTER,cpi=3,arm=ARM_HZ,spi=2625000,rom='periodic 509, paired short rows or minimum 7 clocks',
            input='1191 recorded blocks available after 240 lines, next capture gated by last D2',
            title='1275 snapshots repeated three times each. Not contiguous gameplay.',
            limitations='No live FPGA, IRQ, SD or physical FPS. Separate menu and cold restart tests.'),
        cases={})
    for v,path in ((1160,OLD),(1275,OUT/'arm02')):
        result['versions'][v]={m:digest(path/m/'link/src/obj-nes-100/sd2snes.elf') for m in ('debug','release')}
    for group in ('debug76','release76','free76','title76'):
        for lead in (24,6):
            entry=pair(group,lead)
            result['cases'][f'{group}-{lead}']=entry
            print(group,lead,entry['saved_vblanks'],entry['saved_ack_ms'],len(entry['ppu_mismatch']))
    assert not any(e['ppu_mismatch'] for e in result['cases'].values())
    result['ready']=all(not e['after']['late'] for k,e in result['cases'].items() if k.startswith('title')) and all(e['gate'] for k,e in result['cases'].items() if k.startswith(('debug','release')))
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

if __name__=='__main__':main(sys.argv[1],Path(sys.argv[2]))
