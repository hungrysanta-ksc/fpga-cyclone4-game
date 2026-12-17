# SPDX-License-Identifier: MIT
"""Reconcile the old boot trace, same-scene stock, wide and cold-safe runs."""
import csv
import json
from pathlib import Path
import re
import sys
from collections import Counter
from run_nes_slots1294 import ROOT, PREV, STRIDE, slots
from board_nes_slots1294 import OUT
from report_nes_joint1276 import stats, MASTER, digest
from nes_test_candidates import screen, check


def timing(name):
    folder = ROOT/name/'output_files'
    fit=(folder/'board.fit.rpt').read_text(errors='replace')
    sta=(folder/'board.sta.summary').read_text()
    ports=(folder/'board.sta.rpt').read_text(errors='replace')
    def count(label):
        return int(re.search(r'; '+label+r'\s+; ([0-9,]+)', fit)[1].replace(',',''))
    minima={}
    for key in ('Setup','Hold','Recovery','Removal','Minimum Pulse Width'):
        values=re.findall(r'Model '+key+r'[^\n]*\nSlack : ([-.0-9]+)',sta)
        minima[key]=min(map(float,values))
        assert minima[key]>=0
    assert 'Full Compilation was successful' in (ROOT/name/'compile.log').read_text(errors='replace')
    assert digest(ROOT/name/'inputs/sink-program.hex')==digest(STRIDE/'sink-program.hex')
    return dict(le=count('Total logic elements'),labs=count('Total LABs:  partially or completely used'),
                m9k=count('M9Ks'),slack_ns=minima,unconstrained_ports={
                    k:list(map(int,re.search('Unconstrained '+k+r' Ports\s+;\s+(\d+)\s+;\s+(\d+)',ports).groups()))
                    for k in ('Input','Output')})


def traffic(label):
    a,b=[slots(label+'-'+k) for k in ('stock','wide')]
    assert a==[p for p in b if p[2]>=240] and min(p[2] for p in a)>=242
    reference=(OUT/'game02'/label.split('-')[0]/'smb3-pins.txt').read_bytes().splitlines()
    assert len(reference)>76000
    for prefix in (('1440-1','1440-2') if label.startswith('1440') else (label,)):
        for mode in ('stock','wide'):
            path=ROOT/(prefix+'-'+mode)
            assert 'PASS pin capture' in (path/'smb3-vsim.log').read_text(errors='replace')
            assert (path/'smb3-pins.txt').read_bytes().splitlines()==reference
    if label.startswith('1440'):
        for kind in ('stock','wide'):
            assert slots('1440-2-'+kind)==slots('1440-1-'+kind)
    return dict(original=len(a), visible=len(b)-len(a),total=len(b),exact_pin_samples=len(reference),
                max_latency=max(y-x for x,y,_ in b))


def profile(folder, watch=(921,947,948,970,971)):
    s,rows=stats(folder)
    tx=list(csv.reader((folder/'spi.csv').open()))
    cpu=list(csv.reader((folder/'cpu.csv').open()))
    grants=[tuple(map(int,row)) for row in csv.reader((folder/'grants.csv').open())]
    assert len(grants)==s['rom_reads']
    r=rows if s['title'] else rows[2:]
    summary=dict(vblanks=s['vblanks'],fps=round((len(r)-1)*MASTER/(r[-1]['pub']-r[0]['pub']),4),
                 latest=max(i['pub_line'] for i in rows),last_ack=s['last_ack'],rom_reads=s['rom_reads'],
                 distribution=s['intervals'],ppu_hash=s['ppu_hash'],wire_bytes=s['wire_bytes'])
    if not s['title']:
        counts=Counter()
        details={}
        for i in range(3,len(rows)):
            g=str(i+1)
            a,b=rows[i-1:i+1]
            v=b['vb']-a['vb']
            if v<=2 and b['frame'] not in watch:
                continue
            wait=max((e-t for gen,_,t,e in grants if gen==i+1),default=0)
            first=next((int(x[1]) for x in tx if x[0]==g and x[3]=='233'),None)
            events=[x for x in cpu if x[0]==g]
            early=sum(int(x[5])%65536 for x in events if x[4]=='dma' and int(x[2])==a['vb']+1)
            # The emulator's frame count increments at VBlank. Use the actual
            # SEAL head event, not SPI start, to locate missed upload windows.
            head=next(x for x in events if x[4:]==['head','3'])
            assert int(head[1])==b['seal']
            k=int(head[2])-a['vb']
            if v>2:
                counts['long']+=1
                counts['rom_over_50k']+=wait>50000
                counts['seal_by_second_vblank_entry' if k<2 else 'seal_at_or_after_second_vblank']+=1
            details[b['frame']]=[v,wait,first-a['pub'] if first else None,b['seal']-a['pub'],
                                 k,int(head[3]),early,b['dma']-early,b['pub_line']]
        summary.update(long_intervals=dict(counts),detail=details)
    return summary,rows


def compare(label,mode,scene,lead):
    suffix=f'-{mode}-{scene}dwt-{lead}'
    runs={'1293':PREV/('credit'+suffix)}
    for case in ('stock','wide','warm'):
        runs[case]=ROOT/(label+'-'+case+suffix)
    result={}
    for case,folder in runs.items():
        s,r=profile(folder)
        result[case]=s
        if case=='1293':
            ref=s
            original=r
        if case=='stock':
            cold=r[0]
        assert s['rom_reads']==ref['rom_reads']
        # Timing selects a full right-page DMA or a transfer of the changed
        # columns. Check the source and the published result independently.
        for x,y in zip(r,original,strict=True):
            for key in ('frame','ppu','columns','changed','offset','fast'):
                assert x.get(key)==y.get(key),(folder.name,key,x['frame'])
            delta=abs(x['dma']-y['dma'])
            if delta:
                assert delta==1536-48*x['columns'],(x['frame'],delta)
        s['dma_bytes']=sum(x['dma'] for x in r)
        s['dma_changed_frames']=sum(x['dma']!=y['dma'] for x,y in zip(r,original))
        if case=='warm':
            assert r[0]==cold
            for old in ('1293','stock'):
                s['gain_vs_'+old]=dict(ack_ms=round((result[old]['last_ack']-s['last_ack'])*1000/MASTER,3),
                                       saved=result[old]['vblanks']-s['vblanks'])
    return result


def safety():
    r=json.loads((ROOT/'safety01/guards.json').read_text())
    assert r['sd']['menu_released'] and set(r['menu'])=={'exit','resume','load','turbo'}
    for mode in ('debug','release'):
        assert len(r[mode]['restarts'])==2
        for row in r[mode]['restarts']:
            assert row['no_publish'] and row['cold_map_bytes']==[4096,4096]
        assert {'crc','coverage','ack','token','stop'} <= set(r[mode]['guards'])
    assert '# PASS cold,' in (ROOT/'abort-vsim.log').read_text(errors='replace')
    cuts={}
    for name,event in [('latchedstop','request1290'),('progress_stop','progress')]:
        rows=[x for x in csv.reader((ROOT/name/'cpu.csv').read_text().splitlines()) if x[0]=='67']
        wanted=next(i for i,x in enumerate(rows) if x[4]==event)
        stop=next(i for i,x in enumerate(rows) if x[4]=='stop')
        assert stop>wanted and not any(x[4] in ('dma','ppu','consume') for x in rows[stop:])
        cuts[name]=int(rows[stop][1])-int(rows[wanted][1])
    return dict(guards=r['debug']['guards'],cold_bytes=[4096,4096],menu=r['menu'],
                sd_released=r['sd']['menu_released'],stop_detection_clocks=cuts)


def main(dest):
    check()
    data=dict(scope='M4B NMI snapshots, saturated reads with simulated PSRAM. One measured period per scene repeated for both ARM start phases. Linked 1293 ARM CPI3 and Mesen 65816, modeled queue and tile pipeline. No physical FPS.',
              detail_fields=['gap','max_rom_wait_clocks','first_e9_from_previous_publication',
                             'seal_head_from_previous_publication','seal_vblank_delta','seal_line',
                             'first_vblank_bytes','remaining_bytes','public_line'],
              traffic={scene:traffic(scene) for scene in ('1440-1','197-1')},
              safety=safety(),fits={k:timing(k) for k in ('fit01','fit02')})
    cases={}
    totals={}
    for label,scene in [('1440-1','stage'),('1440-1','title'),('197-1','title')]:
        for mode in ('release','debug'):
            for lead in (24,6):
                key=f'{label}-{mode}-{scene}-{lead}'
                z=cases[key]=compare(label,mode,scene,lead)
                s=z['warm']
                if scene=='stage':
                    totals[key]=(68,s['vblanks'])
                assert s['latest']<=246
                for old in ('1293','stock'):
                    assert s['gain_vs_'+old]['ack_ms']>0 and s['fps']>z[old]['fps']
                print(key,z['1293']['vblanks'],z['stock']['vblanks'],s['vblanks'],s['fps'],
                      s['latest'],s['gain_vs_stock']['ack_ms'],s['gain_vs_1293']['ack_ms'])
    data.update(cases=cases,cadence_30=screen(totals))
    data['links']={m:digest(PREV/'credit/front/row/literal/paced/merge/B03'/m/'link/src/obj-nes-100/firmware.stm')
                   for m in ('debug','release')}
    data['links']['sink']=digest(STRIDE/'sink-program.hex')
    dest.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
