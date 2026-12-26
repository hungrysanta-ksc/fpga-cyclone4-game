# SPDX-License-Identifier: MIT
"""Separate the hardware reference from matched ARM and 65816 replays."""
from itertools import product
from statistics import mean
from unittest.mock import patch
from hashlib import sha256
from play_fps1410 import REPO
from check_fps1412 import ARM,BASE,OUT,LAST
from grid_fps1412 import keys,boundary,phases,stress,late
from hardware_fps1412 import metrics
from compare_fps1406 import read
import compare_fps1406 as compare

modes=('debug','release')

def isolated():
    report={}
    for group,items,names,profiles in [
        ('main',list(dict.fromkeys(keys+boundary)),('paint','shade','packed'),modes),
        ('fade50',late,('prior11','shade','packed'),modes),
        ('obj',['1862/'+str(x) for x in (27500,30000,30300,30500,30700,31000)],
            ('prior11','split','packed'),('debug',)),
        ('tail',['1862/27500'],('prior11','shade','both','packed'),('debug',))]:
        block={}
        for name in names:
            with patch.object(compare,'OUT',LAST if name=='paint' else OUT):
                data={k+'-'+m:compare.case(name,k,m) for k,m in product(items,profiles)}
            if name==names[0]:before=data
            def delta(rel):
                return [k for k,r in data.items() if rel*(r['vb']-before[k]['vb'])>0]
            focus={}
            for source in sorted({key.split('/')[0] for key in data}):
                selected=[r for k,r in data.items() if k.startswith(source+'/')]
                focus[source]=dict(samples=len(selected),vb=sum(v['vb'] for v in selected),
                    max_line=max(r['line'] for r in selected),
                    averages={f:round(mean(r[f] for r in selected),5) for f in
                              ('ready','returned','seal','pre','post','wire','tiles','dma','wait','ack')})
            block[name]=dict(count=len(data),vb_sum=sum(r['vb'] for r in data.values()),
                slower=delta(1),faster=delta(-1),after246={k:r['line'] for k,r in data.items() if r['line']>246},
                focus=focus)
        report[group]=block
    return report

def sequence(name,mode,end,offset):
    base=LAST if name=='paint' else OUT
    d=read(base/'chain'/name/f'{mode}-{end}-{offset}/sequence.json')
    assert len(d['initial'])==len(d['feedback'])==5 and d['identity']
    assert all(r['seal']<r['publish']<r['ack'] for r in d['feedback'])
    return d

def chains():
    report={}
    for scenario,ends,times,names in [
        ('late',phases,(5100,5600),('paint','packed')),
        ('late_stress',stress,(8000,),('paint','packed')),
        ('color',(863,1599,3049),(5300,5600),('prior11','shade','packed')),
        ('color_stress',(1599,3049),(8000,10000),('prior11','packed')),
        ('moving',(18740,18780),(5300,5600),('prior11','packed')),
        ('moving_stress',(18740,18780),(12000,12750,13500),('prior11','packed'))]:
        rows={}
        for m,end,offset in product(modes,ends,times):
            result={}
            for name in names:
                d=sequence(name,m,end,offset)
                if name==names[0]:first=d
                assert d['inputs']==first['inputs'] and d['groups']==first['groups']
                seq=d['feedback']
                result[name]=dict(vb=[v['vb'] for v in seq],line=[v['line'] for v in seq],
                    ack_ms=[v['ack'] for v in seq],pre=[v['pre'] for v in seq],post=[v['post'] for v in seq],
                    seal_ms=[v['seal'] for v in seq],
                    dma_ms=[round(sum(s[1]-s[0] for s in v['dma'] if s[0]>=v['seal']),5) for v in seq],
                    first_dma_ms=[round(min(s[0] for s in v['dma'] if s[0]>=v['seal'])-v['seal'],5) for v in seq],
                    after_dma_ms=[round(v['ack']-v['dma'][-1][1],5) for v in seq],
                    end_ms=round(sum(v['ack'] for v in seq),5))
            rows[f'{m}-{end}-{offset}']=result
        report[scenario]=dict(totals={m:{n:sum(sum(v[n]['vb']) for k,v in rows.items() if k.startswith(m+'-'))
                                  for n in names} for m in modes},rows=rows)
    return report

def verify():
    prior=read(REPO/'analysis/nes-fps1411.json')
    old=read(REPO/'analysis/nes-hardware1411.json')
    info=dict(edition=1412,baseline=1411,compatibility=1410,board_images_unchanged=31,
              physical1411=metrics(old['focus']['1411'],1411),physical1412=None,archives={},
              arm=read(ARM/'checks.json'),routes=read(OUT/'routes.json'),pixels={},
              guards=read(ARM/'guard.json'),faults=read(ARM/'faults.json'),
              fat=read(ARM/'fat.json'),timer=read(ARM/'timer.json'))
    assert info['routes']==read(LAST/'routes.json')
    assert info['fat']['prior_preserved'] and info['timer']['limit']==6000
    assert info['arm']['menu']['menu_released']
    assert sorted(map(len,info['guards'].values()))==[7]*5+[18,18]
    assert info['faults']['debug']==info['faults']['release']
    assert {k:r['error'] for k,r in info['faults']['debug'].items()}==dict(
        tag=6,tag33=6,duplicate=10,ninth=10,evaluation=12,offscreen=10,flip=0)
    for m in modes:
        fw=(ARM/m/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(fw)==info['arm'][m]['flash']<=212992
        assert sha256(fw).hexdigest()==info['arm'][m]['sha256']
        for k in ('jp','jk','adv','jump','chaos'):
            assert read(ARM/(k+'-check.json'))[m]==len(fw)
            f=k+'-'+m+'.spi'
            assert (ARM/f).read_bytes()==(BASE/f).read_bytes()
        counts={}
        for test in ('pins','return','pixels'):
            records=read(ARM/(test+'-'+m+'.json'))
            if test=='return':
                assert len(records)==25 and records['u1860']['nmi_only_mismatches']==56
            for k,row in records.items():
                assert row['valid'] and not row['reconstructed_mismatches']
                assert row['reconstructed_pixels']==57344
                counts[k]=row['reconstructed_pixels']
        info['pixels'][m]=counts
    assert info['pixels']['debug']==info['pixels']['release']
    info['isolated']=isolated()
    info['chain']=chains()
    info['scope']='Matched offered input and ordered replays with one service feedback pass. Moving cases include the 32 observed VBlank CHR writes after NMI on u1860. No new console FPS inferred.'
    return prior,info
