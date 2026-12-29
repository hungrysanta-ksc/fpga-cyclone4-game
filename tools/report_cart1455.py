# SPDX-License-Identifier: MIT
"""Verify 1454 measurements and 1455 functional replays separately."""
import json
from prepare_cart1455 import OUT, PRIOR, MODES


def read(name, root=OUT):
    return json.loads((root/(name+'.json')).read_bytes())


def village(hw):
    log=(OUT/'path/rtl.log').read_text('utf-8-sig')
    for mark in ['# PASS 1454 E9','LINKED e9-21.bin 155','LINKED e9-fixed-15.bin 113',
                 'LINKED e9-fixed-6.bin 50','E9 count=21 accept=0 seals=0 writes=0 decoded=0 E8='+hw['e8']]:
        assert mark in log
    from path1455_e9 import test
    test(arm=True)
    result={}
    for variant in ['candidate','long']:
        before,after=[read('village/'+p+variant+'-replay') for p in ('old-','')]
        old,new=[read('village/'+p+variant+'-prefix') for p in ('old-','')]
        for mode in (MODES if variant=='candidate' else ['debug']):
            for kind in ['bg','zero','zero-rom','obj']:
                assert old[mode][kind]==[[n] for n in range(14,30)]
                assert new[mode][kind]==[[n] if n<=16 else [15,n-15] for n in range(14,30)]
            for a,b in zip(before[mode],after[mode],strict=True):
                n=a['n']
                assert n==b['n'] and a['advanced']==(n<=16) and b['advanced'] and b['column']==1
                if n==21:
                    assert a['lengths']==[hw['rx_zero_prefix']] and b['batches']==[15,6,1]
                    if mode=='debug':assert a['first_reply']==hw['e8']
            assert {r['n'] for r in after[mode]}=={15,16,17,21,28}
        result[variant]=dict(old=before,new=after,prefix_cases_per_mode=64,rejected_controls_per_mode=20)
    return result


def battle():
    ref=read('lagfight/reference')
    assert ref['generation']==5 and len(ref['frames'])==7 and not ref['chr_writes']
    assert ref['active']['changed_elsewhere']==ref['idle']['changed_elsewhere']==0
    cam=read('lagfight/camera')
    assert [a['frame'] for a in cam['camera']]==[380,816]
    x,h,y=[read('lagfight/receiver/'+v+'/result') for v in ('prior-full','hud-full','verified')]
    assert x['digest']==h['digest']==y['digest']
    for r in (x,h,y):
        assert r['debug_release_same_feed'] and r['pixels_checked']==401408
        table=[f['entries'] for f in r.pop('frames')]
        assert all(v==table[0] for v in table)
        r['table']=table[0]
    assert not any(a[2] for a in y['table'])
    assert [a[0] for a,b in zip(y['table'][1:],y['table']) if a[3]!=b[3]]==[34,129]
    key='y132_to_224_b4'
    assert min(x['sustained'][key])>max(h['sustained'][key])>0
    assert not any(y['sustained'][key]) and min(y['sustained']['y129_to_224_b4'])>0
    assert not any(any(v) for v in y['missed'].values())
    legacy=read('legacy/receiver/verified/result')
    assert legacy['pixels_checked']==573440 and all(not any(legacy['stale_%s_pixels'%i]) for i in (34,132))
    guard=read('guard')
    assert len(guard['cases'])==9 and tuple(guard['modes'])==tuple(MODES)
    rooms={}
    for key in ('','ladder-','reentry-','mixed-'):
        a=read('lag-tests/equivalent-candidate-vs-'+key+'candidate-comparison')
        old,new=(a['versions'][i] for i in ('candidate','second'))
        for m in MODES:
            assert [r['pixels_cgram'] for r in old[m]]==[r['pixels_cgram'] for r in new[m]]
        rooms[key.strip('-') or 'room']=dict(line_checks=a['line_checks'],guards=a['guards'])
    return dict(reference=ref,camera=cam,prior=x,fixed_x=h,early_y=y,guard=guard,
                slot1b_pixels=legacy['pixels_checked'],rooms=rooms)


def verify():
    hw=read('hardware')
    a,b=hw['normal'],hw['long']
    assert a['duration_s']==60 and a['runtime']['result']==1 and a['frames']==1750
    assert b['runtime']['result']==5 and b['frames']==3588 and b['last_ack_ms']==123500
    result=dict(hardware1454=hw,jbk=village(b),lag=battle())
    prior=read('prior')
    assert prior['before']['report']['pixels_sha256']==prior['after']['report']['pixels_sha256']
    result['tenchi']={}
    for old,new,count in [('poses01','poses02',18),('flat01','flat02',8)]:
        x=read('receiver/'+old+'/result',PRIOR)
        y=read('receiver/'+new+'/result')
        assert y['digest']==x['digest'] and y['debug_release_same_feed']
        assert y['stale_132_133_mismatches']==[0]*count
        result['tenchi'][new]=dict(digest=y['digest'],frames=count,packets=y['packets'])
    return result


if __name__=='__main__':
    print(list(verify()))
