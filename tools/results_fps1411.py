# SPDX-License-Identifier: MIT
"""Keep physical counters, isolated phase sweeps and ordered replays separate."""
from itertools import product
from statistics import mean
from unittest.mock import patch
from hashlib import sha256
from play_fps1410 import REPO
from check_fps1411 import ARM,BASE,OUT
from grid_fps1411 import keys,boundary,phases,stress,LAST07
from hardware_fps1411 import metrics
from compare_fps1406 import read
import compare_fps1406 as compare

modes=('debug','release')

def isolated():
    report={}
    before={}
    for name in ('lazy','control','band','paint'):
        with patch.object(compare,'OUT',LAST07 if name=='lazy' else OUT):
            rows={k+'-'+m:compare.case(name,k,m) for k,m in product(keys,modes)}
            if name=='lazy':before=rows
            if name=='control':
                assert all(r['vb']==before[k]['vb'] for k,r in rows.items())
            worse=[k for k,r in rows.items() if r['vb']>before[k]['vb']]
            if name=='paint':
                assert not worse
                assert all(r['tiles']==before[k]['tiles'] for k,r in rows.items())
                assert all(compare.case(name,k,m)['line']<=246 for k,m in product(boundary,modes))
            focus={}
            for key in ('849','851','1583','1585'):
                selected=[r for k,r in rows.items() if k.startswith(key+'/')]
                focus[key]=dict(samples=len(selected),vb=[min(r['vb'] for r in selected),max(r['vb'] for r in selected)],
                    max_line=max(r['line'] for r in selected),
                    averages={f:round(mean(r[f] for r in selected),4) for f in
                              ('ready','returned','seal','pre','post','wire','tiles','dma','ack')})
            report[name]=dict(count=len(rows),vb_sum=sum(r['vb'] for r in rows.values()),
                slower=worse,after246={k:r['line'] for k,r in rows.items() if r['line']>246},focus=focus)
    return report

def sequence(name,mode,end,offset):
    base=LAST07 if name=='lazy' else OUT
    d=read(base/'chain'/name/f'{mode}-{end}-{offset}/sequence.json')
    assert len(d['initial'])==len(d['feedback'])==5 and d['identity']
    assert all(r['seal']<r['publish']<r['ack'] for r in d['feedback'])
    return d

def chains():
    report={}
    for scenario,ends,times,names in [
        ('late',phases,(5100,5600),('lazy','band','paint')),
        ('late_stress',stress,(8000,),('lazy','band','paint')),
        ('color',(863,1599),(5300,5600),('control','paint')),
        # At 5100 us a control run repartitions the final palette (4 -> 3).
        # No matched timing claim with an unused service sample.
        ('color_unpaired',(863,1599),(5100,),('paint',))]:
        rows={}
        for m,end,offset in product(modes,ends,times):
            result={}
            for name in names:
                d=sequence(name,m,end,offset)
                if name==names[0]:first=d
                assert d['inputs']==first['inputs'] and d['groups']==first['groups']
                seq=d['feedback']
                if scenario.startswith('color') and name=='paint':
                    assert all(r['vb']==2 for r in seq)
                    assert all(r['line']<=246 for r in seq[:2])
                result[name]=dict(vb=[v['vb'] for v in seq],line=[v['line'] for v in seq],
                                  ack_ms=[v['ack'] for v in seq],pre=[v['pre'] for v in seq],
                                  post=[v['post'] for v in seq])
            rows[f'{m}-{end}-{offset}']=result
        report[scenario]=dict(totals={m:{n:sum(sum(v[n]['vb']) for k,v in rows.items() if k.startswith(m+'-'))
                                  for n in names} for m in modes},rows=rows)
    return report

def verify():
    prior=read(REPO/'analysis/nes-fps1410.json')
    old=read(REPO/'analysis/nes-hardware1407.json')
    info=dict(edition=1411,baseline=1407,compatibility=1410,board_images_unchanged=31,
              physical1407=metrics(old['focus']['1407'],1407),physical1411=None,archives={},
              arm=read(ARM/'checks.json'),routes=read(OUT/'routes.json'),pixels={},
              guards=read(ARM/'guard.json'),fat=read(ARM/'fat.json'),timer=read(ARM/'timer.json'))
    assert info['routes']==read(BASE/'routes.json')
    assert info['fat']['prior_preserved'] and info['timer']['limit']==6000
    assert info['arm']['menu']['menu_released']
    assert sorted(map(len,info['guards'].values()))==[7,7,18,18]
    for m in modes:
        fw=(ARM/m/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(fw)==info['arm'][m]['flash']<=212992
        assert sha256(fw).hexdigest()==info['arm'][m]['sha256']
        for k in ('jp','jk','adv','jump','chaos'):
            assert read(ARM/(k+'-check.json'))[m]==len(fw)
            f=k+'-'+m+'.spi'
            assert (ARM/f).read_bytes()==(BASE/'arm01'/f).read_bytes()
        counts={}
        for test in ('pins','return','pixels'):
            records=read(ARM/(test+'-'+m+'.json'))
            for k,row in records.items():
                assert row['valid'] and not row['reconstructed_mismatches']
                assert row['reconstructed_pixels']==57344
                counts[k]=row['reconstructed_pixels']
        info['pixels'][m]=counts
    assert info['pixels']['debug']==info['pixels']['release']
    info['isolated']=isolated()
    info['chain']=chains()
    info['scope']='Independent snapshots at matched input offsets and selected ordered snapshots with one 65816 service feedback pass. No new console counter or inferred 60-second FPS.'
    return prior,info
