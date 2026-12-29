# SPDX-License-Identifier: MIT
"""Verify 1453 measurements and 1454 functional replays separately."""
import json
from prepare_cart1454 import OUT, PRIOR, MODES


def read(name, root=OUT):
    return json.loads((root/(name+'.json')).read_bytes())


def village():
    stats=read('path/stats')
    assert len(stats)==3600
    ends=[stats[k-1]['sp'] for k in (1200,2400,3600)]
    assert ends==[253]*3
    result=dict(nes_frames=len(stats),end_sp=ends,scan=read('path/scan'))
    result['overflow']=read('path/rtl-match')
    assert result['overflow']==dict(source=918,discarded=1,committed=2,groups=29)
    assert result['scan']['groups']['33']==8
    before,after=(read('path/'+v+'-frames') for v in ('base','candidate'))
    assert len(before)==len(after)==6
    result['samples']={}
    for k,d in after.items():
        assert d['diff']==before[k]['diff']==[0]*5
        pixels=d['sample']['pixels_sha256']
        assert pixels==before[k]['sample']['pixels_sha256']
        result['samples'][k]=dict(first=d['first'],groups=d['groups'],pixels_sha256=pixels)
    for v in ('base','candidate','long'):
        result[v]={}
        for suite,count in [('results',72),('dialogue',45)]:
            rows=read(f'village/{v}-{suite}')
            for key,r in rows.items():
                assert r['traffic']==r['retired'] and r['frames']==count
                assert r['peak_outstanding']<=4 and r['per_cycle_stack'][-2]==r['per_cycle_stack'][-1]
                assert r['sha']==result.get('base',{}).get(suite,{}).get(key,r)['sha']
            result[v][suite]=rows
        faults=read(f'village/{v}-faults')
        for cases in faults.values():
            assert len(cases)==13
            for name,d in cases.items():
                ok=name=='control' or (v!='base' and name in ('header','crc','final_crc'))
                assert d['advanced']==ok
                if ok:
                    assert d['sent']==d['retired']==d['e1']==104 and d['ea']==4
        result[v]['faults']=faults
    clock=read('village/clock')
    assert any(r.get('deadline')==6000 for r in clock)
    assert any(r['variant']=='long' and r['limit']==0 and r.get('stop') and
               r['ticks'][-1]==360000 and r['displayed'][-1]==8 for r in clock)
    wrap=read('village/wrap')
    for r in wrap.values():
        assert r['generations']==[65531,65533,65535,0,1] and r['sent']==r['retired']
    result.update(clock=clock,wrap=wrap)
    guards=(OUT/'jbr/guards.log').read_text('utf-8-sig').splitlines()
    for marker in ('1452 cannot share','shared CHR','boot share','JBK 2.625/5.25'):
        assert any('PASS '+marker in line for line in guards)
    result['rtl']=['prior blocked','stable overlap','dirty and wrap','STOP and boot','SPI 16 phases']
    return result


def battle():
    ref=read('lagfight/reference')
    assert ref['generation']==4 and ref['slot']=='1b' and len(ref['rows'])==10
    assert not any(r['hud_mismatches'] for r in ref['rows'])
    x,y=(read('lagfight/receiver/'+v+'/result') for v in ('prior','candidate'))
    assert x['digest']==y['digest']
    for r in (x,y):
        assert r['debug_release_same_feed'] and r['pixels_checked']==573440 and r['packets']==169
        r['scroll_entries']=[len(f['entries']) for f in r.pop('frames')]
    for line in (34,132):
        k=f'stale_{line}_pixels'
        assert min(x[k])>0 and y[k]==[0]*10
    rooms={}
    for key in ('','ladder-','reentry-','mixed-'):
        a=read('lag-tests/equivalent-candidate-vs-'+key+'candidate-comparison')
        old,new=(a['versions'][i] for i in ('candidate','second'))
        for m in MODES:
            assert [r['pixels_cgram'] for r in old[m]]==[r['pixels_cgram'] for r in new[m]]
        rooms[key.strip('-') or 'room']=dict(line_checks=a['line_checks'],guards=a['guards'])
    return dict(source=ref['rows'],old=x,new=y,rooms=rooms)


def verify():
    hw=read('hardware')
    assert hw['duration_s']==60 and hw['runtime']['result']==1 and hw['frames']==1127
    assert hw['runtime']['sent']==hw['runtime']['retired']==9640
    result=dict(hardware1453=hw,jbk=village(),lag=battle())
    prior=read('prior')
    assert prior['before']['report']['pixels_sha256']==prior['after']['report']['pixels_sha256']
    result['tenchi']={}
    for old,new,count in [('candidate03','poses01',18),('flatcandidate02','flat01',8)]:
        x=read('receiver/'+old+'/result',PRIOR)
        y=read('receiver/'+new+'/result')
        assert y['digest']==x['digest'] and y['debug_release_same_feed']
        assert y['stale_132_133_mismatches']==[0]*count
        result['tenchi'][new]=dict(digest=y['digest'],frames=count,packets=y['packets'])
    return result


if __name__=='__main__':
    print(list(verify()))
