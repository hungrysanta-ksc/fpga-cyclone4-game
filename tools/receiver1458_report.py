# SPDX-License-Identifier: MIT
"""Bind distinct receiver tests to the current input ROMs and ARM stream."""
import json
import sys
from receiver1458_test import OUT,client
from receiver1458_menu import inventory
import receiver1458_mix as mixed


def load(file):
    return json.loads((OUT/file).read_bytes())


def history(slot):
    a=load(f'mn4/bank-{slot}-1/summary.json')
    b=load(f'mn4/bank-{slot}-1-aligned/summary.json')
    assert a['synthetic'] and b['synthetic']
    # The initial paused baseline predates the aligned switch.
    assert not a.get('aligned',False) and b['aligned']
    assert a['rows'][1][-1][3:]==[0,7] and b['rows'][1][-1][3:]==[40,1023]
    assert a['rows'][2]==b['rows'][2]
    assert a['fit']['shift']==[-40,8] and b['fit']['shift']==[0,0]
    assert a['fit']['count']>0==b['fit']['count']
    for ctrl in [a,b]:
        for key,v in ctrl['tests'].items():
            data=client.program('mn4',raw=True) if key[0]=='1' else client.prior('mn4')[1]
            assert v['program']==client.digest(data)
            assert v['source']==a['tests']['00']['source']
            assert v['bg1sc']==[[0,49],[127,49],[167,56],[168,81 if key[1]=='1' else 49]]
            if ctrl==b or key[1]=='0':assert v['rgb']==a['tests']['00']['rgb']
            else:assert v['rgb']!=a['tests']['00']['rgb']
    return dict(synthetic_history=True,slot=slot,old=a['fit'],aligned=b['fit'])


def report(edition,samples):
    rows=inventory()
    regular=load('rawmenus.json')
    active=load('rawactive03.json')
    assert set(rows)==set(regular) and set(active)=={r['representative'] for r in rows.values()}
    feed,_,cgram,wanted=mixed.stream(edition)
    rgb=[client.digest(frame) for frame in wanted]
    replays=[(mask,load(f'mix{mask}.json')) for mask in [0,2,16]]
    assert all(set(active)==set(records) for _,records in replays)
    lag=[]
    for sha,row in rows.items():
        board=row['representative']
        assert all(regular[sha][k]==v for k,v in row.items())
        split=load(board+'/split1458/summary.json')
        base=split['old0']
        assert base['program']==client.digest(client.prior(board)[1])
        assert split['old2']['errors']==[7407,7407,7333,7333,7046,7046,7046]
        assert split['new18']['rgb_sha256']==split['old2']['rgb_sha256']
        for key,test in split.items():
            assert test['feed']==base['feed'] and test['pixels_checked']==7*256*224
            assert test['program']==(sha if key.startswith('new') else base['program'])
            if key not in ('old2','new18'):
                assert test['rgb_sha256']==base['rgb_sha256'] and not any(test['errors'])
        assert max(split['new0']['show_lines'])<=246
        lag.append(dict(board=board,feed=base['feed'],pixels_cgram=base['pixels_cgram'],
                        latest=max(split['new0']['show_lines']),
                        ack_delta=split['new0']['show_ticks'][-1]-base['show_ticks'][-1]))
        for mask,cases in [(18,regular[sha]['cases']),(30,active[board])]:
            assert [c['menu_requests'] for c in cases]==[[1,5],[1,5],[1]]
            assert all(c['program']==sha and set(c['enables'])=={0,mask} for c in cases)
        for mask,records in replays:
            r=records[board]
            assert r['program']==sha and r['feed']==client.digest(feed)
            assert r['pixels_cgram']==cgram and r['rgb_sha256']==rgb
            assert r['missed_mask']==mask and r['interruptions']==(3 if mask else 0)
            assert r['enable_masks']==[0,18,30] and r['errors']==[0]*3
    assert len({(l['feed'],l['pixels_cgram']) for l in lag})==1
    profiles={p for r in rows.values() for p in r['profiles']}
    assert profiles=={f'{n}-{m}' for n in client.AUDIT for m in ('release','debug')}
    slots=[]
    for sample in samples:
        p=load(sample+'/summary.json')
        board=p['board']
        tests=p['tests']
        old0=tests['old0']
        assert p['edition']==edition
        assert all(t['feed']==old0['feed'] and t['pixels_cgram']==old0['pixels_cgram']
                   for t in tests.values())
        for k,v in tests.items():
            expected=client.program(board,raw=True) if k.startswith('new') else client.prior(board)[1]
            assert v['program']==client.digest(expected)
        assert not any(old0['errors'])
        flat=len({(h,v) for i,y,n,h,v in p['table']})==1
        if flat:assert tests['old2']['rgb_sha256']==old0['rgb_sha256']
        else:assert min(tests['old2']['errors'])>0
        assert tests['old2']['rgb_sha256']==tests['new18']['rgb_sha256']
        assert all(tests[k]['rgb_sha256']==old0['rgb_sha256'] for k in ['new0','new2','new16'])
        if p['slot']=='catseq':
            seq=json.loads((OUT.parent/'scenes/sequence.json').read_bytes())
            assert old0['feed']==seq['feed_sha256'] and old0['pixels_cgram']==seq['pixels_cgram']
            assert p['tables']==seq['tables']
        else:
            linked=OUT.parent/f"scenes/link-{p['slot']}.json"
            if linked.is_file():
                expected=json.loads(linked.read_bytes())
                assert expected['feed_sha256']==old0['feed']
                assert expected['pixels_cgram']==old0['pixels_cgram']
                assert expected['table']==p['table']
        translation=OUT/sample/'translation.json'
        geometry=json.loads(translation.read_bytes()) if translation.is_file() else None
        if geometry:assert geometry['changed']==tests['old2']['errors'][0]
        slots.append(dict(board=board,translation=geometry,key=p['slot'],packets=old0['packets'],feed=old0['feed'],
                          flat=flat,cut=old0['reload_line'],errors={k:t['errors'] for k,t in tests.items()},
                          old_ack=old0['show_lines'],new_ack=tests['new0']['show_lines'],
                          delta=p['ack_delta'],extra_vblanks=p['extra_vblanks']))
    fault=load('mn4/faultscatrun1/run/summary.json')
    assert len(fault['cases'])==26 and fault['cases']['bank']['changed']==0
    assert fault['program']==client.digest(client.prior('mn4')[1])
    result=dict(normal_split=lag,edition=edition,
                history=[history(pose) for pose in ('cat','catrun1')],
                catrun1_controls=len(fault['cases']),profiles=len(profiles),boards=len(client.AUDIT),programs=len(rows),
                menu_cases=len(rows)*6,mixed_frames=len(rows)*9,feed=client.digest(feed),
                cgram_and_pixels=cgram,slots=slots,
                scope='Mesen on supplied captures with unpaced packet replay. Premature HDMA termination was injected. The actual hardware trigger remains unverified.')
    print(json.dumps(result,indent=2))
    (OUT/'report.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    report(int(sys.argv[1]),['mn4/stream1458','x5u/stream1458']+sys.argv[2:])
