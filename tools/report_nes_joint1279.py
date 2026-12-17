# SPDX-License-Identifier: MIT
"""Report 1279 timing changes against the identical 1278 stripe06 receiver."""
import csv,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from run_nes_joint1279 import ROOT,PREV,CLIENT
from report_nes_joint1276 import stats,digest,MASTER
from report_nes_joint1278 import polls,timing

def meter(folder,rows):
    cpu=defaultdict(list)
    with (folder/'cpu.csv').open() as f:
        for g,t,_,_,op,arg in csv.reader(f):
            if op=='col' or (op=='head' and arg=='10') or (op=='ack' and arg.startswith('000a')):
                cpu[int(g)].append((int(t),arg if op=='col' else op))
    assert len(cpu)==sum('columns' in x for x in rows)
    parts=Counter()
    ready=[]
    for g,events in cpu.items():
        n=rows[g-1]['columns']
        counts=Counter(x for _,x in events)
        assert counts==dict(head=1,ack=1,dispatch=32,write=n,compare=32-n,service=32,finish=1),counts
        for (t,k),(tt,_) in zip(events,events[1:]):
            parts[k]+=tt-t
        ready.append((rows[g-1]['capture_ready']-events[-1][0])*1000/MASTER)
    if not cpu:return {}
    return dict(frames=len(cpu),mean_ms={k:round(v*1000/MASTER/len(cpu),4) for k,v in parts.items()},
                first_ready_after_return_ms=round(min(ready),4),available=sum(t<=0 for t in ready))

def summary(folder,s,rows,ref,base,stage,measured):
    for x,y in zip(rows,ref,strict=True):
        for k in ('frame','ppu','e1','columns','changed','offset'):
            assert x.get(k)==y.get(k),(folder.name,x['frame'],k)
    z={k:s[k] for k in ('vblanks','intervals','last_ack','first_two_lines','late','max_line',
                         'dma_bytes','byte_by_op','arm_driver_wire_ms','ppu_hash')}
    z['ack_gain_ms']=round(1000*(base['last_ack']-s['last_ack'])/MASTER,4)
    z['driver_cycles']=sum(s['driver']['225'][:4])
    assert s['driver']['225'][4]==5250000
    if not stage:return z
    z.update(fps=s['fps'],service=meter(folder,rows) if measured else None,
             E0=polls(folder,rows),misses=s['misses'])
    assert sum(z['E0']['counts'].values())*20==s['byte_by_op']['E0']
    z['published']={r['frame']:r['pub_line'] for r in rows if r['frame'] in (910,974)}
    if measured:
        assert not z['service']['available']
        z['adjacent_input']=[]
        spi=list(csv.reader((folder/'spi.csv').open()))
        first={}
        for g,t,e,op,n,k in spi:
            if int(op)==209:first.setdefault(int(g),[]).append(int(t))
        for i in range(3,len(rows)):
            a,b=rows[i-1:i+1]
            if b['vb']-a['vb']<4:continue
            r=a['capture_ready']
            calls=[t for t in first[i] if t>=r]
            z['adjacent_input'].append(dict(frame=b['frame'],vblanks=b['vb']-a['vb'],
                ready_before_pub_ms=round((a['pub']-r)*1000/MASTER,3),
                d1_before_pub=sum(t<a['pub'] for t in calls),
                after_pub_to_seal_ms=round((b['seal']-a['pub'])*1000/MASTER,3),
                seal_to_pub_ms=round((b['pub']-b['seal'])*1000/MASTER,3)))
    return z

def main(path):
    checks=json.loads((ROOT/'guard01/guards.json').read_text())
    assert checks['client']==CLIENT.name and checks['sd']['menu_released']
    assert set(checks['menu'])=={'exit','resume','load','turbo'}
    faults=json.loads((ROOT/'fault01/results.json').read_text())
    assert {k:v[:4] for k,v in faults.items()}==dict(stale='e00a',cross='e00a',omitted='e00a',stop='e40a')
    driver=json.loads((ROOT/'driver01/driver.json').read_text())
    previous=timing('fit02','stripe06')
    assert previous['program']==digest(CLIENT/'sink-program.hex')
    out=dict(scope='3 CPI Thumb, timed SPI and periodic ROM grants, Mesen 65816. Capture ready at line 240. Separate title and stage traces.',
             selected='B03',unchanged_board_1278=previous,guards=checks,faults=faults,driver=driver,cases={})
    ready=True
    for mode in ('release','debug'):
        guards=checks[mode]
        assert guards['bad_identity'] and guards['firmware']['free']>=0
        assert set(guards['guards'])=={'ack','coverage','crc','ineligible','missing_target','stop','token'}
        assert all(r['no_publish'] and r['cold_map_bytes']==[4096,4096] for r in guards['restarts'])
        assert len(driver[mode])==10 and {k for k,v in driver[mode].items() if v['success']}=={'clean','delay'}
        for part in ('stage','title'):
            stage=part=='stage'
            for lead in (24,6):
                baseline=PREV/f'B01-{mode}-{"dma" if stage else "title"}06-{lead}'
                base,ref=stats(baseline)
                case=out['cases'][f'{mode}-{part}-{lead}']={}
                for trial in ('B01','B02','B03'):
                    measured=trial!='B01' or (stage and mode=='release')
                    folder=ROOT/f'{trial}-{mode}-{part}-{lead}' if measured else baseline
                    s,rows=stats(folder)
                    if trial=='B01' and measured:
                        assert [{k:v for k,v in r.items() if k!='capture_ready'} for r in rows]==ref
                    case[trial]=z=summary(folder,s,rows,ref,base,stage,measured)
                    if trial=='B03':
                        if stage:
                            assert s['vblanks']<base['vblanks'] and z['ack_gain_ms']>0
                            ready &= s['vblanks']<=102 and s['fps']>=40
                        ready &= not s['late'] and max(s['first_two_lines'])<=246
                        print(mode,part,lead,z['vblanks'],z['ack_gain_ms'],len(s['late']),s.get('fps'))
    out['passes_speed_and_lines']=ready
    path.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
