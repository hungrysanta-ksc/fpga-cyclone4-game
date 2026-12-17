# SPDX-License-Identifier: MIT
"""Matched sink-progress controls. Never add polling occupancy to the time saved."""
import csv, json, re, sys
from pathlib import Path
from run_nes_joint1276 import ARM_HZ, MASTER, BOARD
from report_nes_joint1276 import stats, digest
from stage_nes_joint1277 import ROOT

def timing():
    t=ROOT/'time01'
    output=t/'output_files'
    assert 'Successful' in (output/'board.fit.summary').read_text()
    sta=(output/'board.sta.summary').read_text()
    slack={}
    for kind in ['Setup','Hold']:
        slack[kind]=min(map(float,re.findall(r'Type .*?Model '+kind+r'.*?\nSlack\s*:\s*([-.0-9]+)',sta)))
    for port in ('MOSI','MISO','SCK','SS'):
        body=(t/f'SPI_{port}.rpt').read_text(errors='replace')
        slack[port]=float(re.search(r'Worst case slack is ([-.0-9]+)',body)[1])
    assert min(slack.values())>=0
    sim=(ROOT/'spi04/sim.log').read_text(errors='replace')
    assert 'Errors: 0,' in sim
    phases=re.findall(r'# PASS phase=(\d+) half_ps=(\d+)',sim)
    assert phases==[(str(i),str(190476 if i<8 else 95238)) for i in range(16)]
    return dict(internal_slack_ns=slack,io_budget_ns=dict(input=15,output=25),
                phases_per_rate=8,electrical_signoff=False,program=digest(BOARD/'sink-program.hex'))

def compare(trial,mode,part,lead,base,ref):
    folder=ROOT/f'{trial}-{mode}-{part}-{lead}'
    summary,rows=stats(folder)
    for x,y in zip(ref,rows,strict=True):
        for key in ('frame','dma','e1','ppu'):
            assert x[key]==y[key],(folder.name,x['frame'],key)
    result={k:summary[k] for k in ('vblanks','last_ack','max_line','late','wire_bytes','poll_bytes',
                     'dma_bytes','transfers','arm_driver_wire_ms','fast','ppu_hash','stream_hash')}
    result['ack_gain_ms']=round(1000*(base['last_ack']-summary['last_ack'])/MASTER,4)
    if part=='title':return result
    result['fps']=summary['fps']
    counts=[0,0,0]
    with (folder/'spi.csv').open() as fp:
        for gen,start,_,op,_,_ in csv.reader(fp):
            if int(gen)<=3 or op!='224':continue
            f=rows[int(gen)-1]
            counts[int(int(start)>=f['seal'])+int(int(start)>=f['ack'])]+=1
    assert 20*sum(counts)==summary['byte_by_op']['E0']
    result['E0_before_seal_wait_ack_after_ack']=counts
    if trial=='F02':
        assert summary['driver']['225'][4]==5250000 and base['driver']['225'][4]==2625000
        result['late_dma']=summary['misses']
        result['gain_pct']=round(100*(summary['fps']/base['fps']-1),2)
    sample=ROOT/f'{trial}-{mode}-polls-{lead}'
    if trial=='F02' or (trial in ('C01','base') and mode=='release'):
        measured,check=stats(sample)
        assert check==rows and measured['driver']==summary['driver']
        seen=measured['repeated']
        cost={}
        for reason,n in seen.items():
            op=reason[:2]
            before,setup,end,after,hz=summary['driver'][str(int(op,16))]
            cost[reason]=round(n*1000*((before+setup+end+after)/ARM_HZ+(8 if op=='D0' else 20)*8/hz),3)
        result.update(repeated=seen,repeated_driver_wire_ms=cost)
    return result

def main(output):
    guards=json.loads((ROOT/'guard04/guards.json').read_text())
    assert guards['sd']['menu_released'] and 'exit' in guards['menu']
    report=dict(selected='F02',controls={'base':'1275','old':'1160'},timing=timing(),
                scope='ARM 3 CPI, SPI driver and wire model, periodic ROM slots, Mesen 65816. No hardware FPS.',
                guards=guards,cases={})
    ready=True
    for mode in ['release','debug']:
        assert guards[mode]['firmware']['free']>=0
        assert all(x['cold_map_bytes']==[4096,4096] and x['no_publish'] for x in guards[mode]['restarts'])
        assert set(guards[mode]['guards'])=={'ack','coverage','crc','ineligible','missing_target','stop','token'}
        for lead in (24,6):
            for part in ('progress','title'):
                base,ref=stats(ROOT/f'base-{mode}-{part}-{lead}')
                trials=['base','C01','F02']
                if part=='progress':
                    trials+=['old','D01','E02']
                    if mode=='release':trials+=['A01','B01']
                entries={t:compare(t,mode,part,lead,base,ref) for t in trials}
                case=f'{mode}-{part}-{lead}'
                report['cases'][case]=entries
                f=entries['F02']
                ready &= (not f['late'] and f['ack_gain_ms']>0 and
                          (part=='title' or (f['fps']>=40 and f['gain_pct']>0)))
                print(case,base['vblanks'],f['vblanks'],f.get('fps'),f['ack_gain_ms'],len(f['late']))
    report['timing_gate']=ready
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':main(Path(sys.argv[1]))
