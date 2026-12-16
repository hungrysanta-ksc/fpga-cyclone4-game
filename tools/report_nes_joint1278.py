# SPDX-License-Identifier: MIT
"""Compare the entire stage including non-column frames, at the same two starts."""
import csv,json,re,sys
from collections import Counter
from pathlib import Path
from stage_nes_joint1278 import ROOT,PREV
from report_nes_joint1276 import stats,digest,MASTER

def timing(name,client):
    folder=ROOT/name
    output=folder/'output_files'
    report=(output/'board.fit.summary').read_text()
    assert 'Successful' in report
    sta=(output/'board.sta.summary').read_text()
    slack={}
    for kind in ('Setup','Hold'):
        slack[kind]=min(map(float,re.findall(r'Type .*?Model '+kind+r'.*?\nSlack\s*:\s*([-.0-9]+)',sta)))
    for port in ('MOSI','MISO','SCK','SS'):
        body=(folder/f'SPI_{port}.rpt').read_text(errors='replace')
        slack[port]=float(re.search(r'Worst case slack is ([-.0-9]+)',body)[1])
    assert min(slack.values())>=0
    program=digest(ROOT/client/'sink-program.hex')
    assert program==digest(ROOT/(name+'-inputs')/'sink-program.hex')
    return dict(le=re.search(r'Total logic elements : (.*)',report)[1],
                slack_ns=slack,program=program,io_budget_ns=dict(input=15,output=25),
                electrical_signoff=False,free_B=json.loads((ROOT/client/'build.json').read_text())['physical_free_B'])

def polls(folder,rows):
    # Use the actual queue head and return, not the host submission time.
    span={}
    counts=Counter()
    with (folder/'cpu.csv').open() as f:
        for gen,t,_,_,op,arg in csv.reader(f):
            g=int(gen)
            if g<=3:continue
            if op=='head' and arg=='10':span[g]=[int(t)]
            if op=='ack' and arg.startswith('000a'):span[g].append(int(t))
    assert len(span)==sum('columns' in row for row in rows[3:])
    with (folder/'spi.csv').open() as f:
        for gen,start,_,op,_,_ in csv.reader(f):
            g,t=int(gen),int(start)
            if g<=3 or op!='224':continue
            row=rows[g-1]
            if g in span and span[g][0]<=t<span[g][1]:counts['column']+=1
            elif t<row['seal']:counts['other_before_seal']+=1
            elif t<row['ack']:counts['seal_to_ack']+=1
            else:counts['after_ack']+=1
    return dict(counts=dict(counts),column_service_ms=round(1000*sum(b-a for a,b in span.values())/MASTER,3))

def compare(ref,rows,base,s,part,folder):
    stage=part=='progress'
    width=Counter()
    pre=0
    for x,y in zip(ref,rows,strict=True):
        assert (x['frame'],x['ppu'])==(y['frame'],y['ppu'])
        n=y.get('columns',0)
        if n:
            width[n]+=1
            assert 1<=n<=3 and 0<=y['offset']<=64-2*n and y['offset']%2==0
            assert x['e1']-y['e1']==8*211-27-48*n
            delta=x['dma']-y['dma']
            assert delta in (0,1536-48*n)
            pre+=int(delta==0)
        else:
            assert (x['dma'],x['e1'])==(y['dma'],y['e1'])
    result={k:s[k] for k in ('vblanks','last_ack','max_line','late','wire_bytes','poll_bytes','dma_bytes',
                             'arm_driver_wire_ms','fast','ppu_hash','first_two_lines','byte_by_op','intervals')}
    result.update(width=dict(width),full_dma_with_column=pre,
                  ack_gain_ms=round(1000*(base['last_ack']-s['last_ack'])/MASTER,4))
    if stage:
        result['fps']=s['fps']
        result['E0']=polls(folder,rows)
        assert 20*sum(result['E0']['counts'].values())==s['byte_by_op']['E0']
        result['selected_frames']=[{k:v for k,v in row.items() if k in (
            'frame','e1','dma','vb','pub_line','columns','changed','ack')} for row in rows if row['frame'] in (910,974)]
        result['late_dma']=s['misses']
    return result

def main(file):
    guards=json.loads((ROOT/'guard01/guards.json').read_text())
    assert guards['client']=='stripe06' and guards['sd']['menu_released'] and 'exit' in guards['menu']
    faults=json.loads((ROOT/'fault01/results.json').read_text())
    assert {k:v[:4] for k,v in faults.items()}==dict(stale='e00a',cross='e00a',omitted='e00a',stop='e40a')
    report=dict(scope='Linked ARM at 3 CPI, SPI driver and wire model, periodic ROM slots, Mesen 65816. No hardware FPS.',
                timing={c:timing(f,c) for c,f in [('stripe05','fit01'),('stripe06','fit02')]},
                guards=guards,faults=faults,cases={})
    ready=True
    for mode in ('release','debug'):
        assert guards[mode]['firmware']['free']>=0 and guards[mode]['bad_identity']>0
        assert all(x['cold_map_bytes']==[4096,4096] and x['no_publish'] for x in guards[mode]['restarts'])
        assert set(guards[mode]['guards'])=={'ack','coverage','crc','ineligible','missing_target','stop','token'}
        for lead in (24,6):
            for part in ('progress','title'):
                stage=part=='progress'
                key=f'{mode}-{part}-{lead}'
                base,ref=stats(PREV/f'F02-{key}')
                case=report['cases'][key]={'1277':compare(ref,ref,base,base,part,PREV/f'F02-{key}')}
                for trial,client,suffix in [('A02','receiver',''),('B01','stripe05','05'),('B01','stripe06','06')]:
                    section=('stage' if not suffix else 'dma') if stage else 'title'
                    s,rows=stats(ROOT/f'{trial}-{mode}-{section}{suffix}-{lead}')
                    assert s['driver']['225'][4]==5250000
                    result=case[client]=compare(ref,rows,base,s,part,ROOT/f'{trial}-{mode}-{section}{suffix}-{lead}')
                    if client=='stripe06':
                        if stage:
                            assert all(r['pub_line']<=246 and r['changed']==30 for r in result['selected_frames'])
                            ready &= s['fps']>=40 and s['vblanks']<=102
                        ready &= not s['late'] and max(s['first_two_lines'])<=246
                        print(key,s['vblanks'],result['ack_gain_ms'],len(s['late']),result['width'],s.get('fps'))
    report['passes_speed_and_lines']=ready
    file.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
