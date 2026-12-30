# SPDX-License-Identifier: MIT
"""Bind the final 1458 repeat trial to replays and compare ACK timing.

Run with no arguments for the full suite, or pass a list of case keys.
Run --summary after narrower invocations to rebuild the aggregate.
"""
import json,sys
from unittest.mock import patch
import receiver1458_slots as slots
from receiver1458_shift import compare
from receiver1458_test import OUT
ROOT=OUT/'repeat'
ARM=OUT.parent/'repeat'
TESTS={
    'akuma': ('vrc6',('akuma','akuma'),44,'streamAkuma'),
    'catnmi': ('mn4',('cat','catnmi'),167,'streamNmi'),
    'catseq': ('mn4',('cat','catseq'),167,'streamSequence'),
    'cat': ('mn4',('cat','cat'),168,'stream1458'),
    'catrun1': ('mn4',('cat','catrun1'),167,'streamSteady167'),
    'catrun1b': ('mn4',('cat','catrun1'),168,'streamSteady168'),
    'castle': ('x5u',('castle','castle'),37,'streamCastle'),
    'a': ('x5u',('castle','a'),43,'stream1458'),
    'latest': ('x5u',('castle','latest'),127,'streamLatest')
}


def run(key):
    board,scene,cut,_=TESTS[key]
    with patch.object(slots,'OUT',ROOT):
        slots.exercise(1458,board,scene,cut,key,stream=True,trial='repeat')
    dest=ROOT/board/key
    (dest/'translation.json').write_text(json.dumps(compare(dest),indent=2)+'\n')



def read(p):
    return json.loads((p/'summary.json').read_bytes())


def timing(before,after):
    delta=[y-x for x,y in zip(before['show_ticks'],after['show_ticks'],strict=True)]
    return dict(clocks=delta,vblanks=[round(d/(1364*262)) for d in delta])


def summarize_slot(key):
    from receiver1458 import digest,program,prior
    board,_,cut,name=TESTS[key]
    dest=ROOT/board/key
    base=read(OUT/board/name)['tests']
    trial=read(dest)
    assert trial['trial']=='repeat'
    t=trial['tests']
    assert t.keys()==base.keys()=={'old0','old2','new0','new2','new16','new18'}
    for label,q in t.items():
        assert q['program']==digest(program(board,raw=True) if label.startswith('new') else prior(board)[1])
        assert q['reload_line']==cut and q['feed']==t['new0']['feed']
        assert len(q['show_lines'])==(4 if key=='catseq' else 3)
        assert all(225<=line<262 for line in q['show_lines'])
        reference=base['old2' if label in ('old2','new18') else 'old0']
        for field in ('rgb_sha256','pixels_cgram','errors'):
            assert q[field]==reference[field],(key,label,field,q[field],reference[field])
        if label not in ('old2','new18'):
            assert not any(q['errors'])
    p=t['new0']
    return dict(board=board,cut=cut,frames=len(p['show_lines']),program=p['program'],feed=p['feed'],
                first_bound=base['old0']['feed'],old_ch1=t['old2']['errors'],new_ch1=t['new2']['errors'],
                new_ch4=t['new16']['errors'],negative_both=t['new18']['errors'],lines=p['show_lines'],
                combined=timing(base['old0'],p),arm=timing(base['new0'],p),receiver=timing(t['old0'],p))


def bank_tests():
    controls={}
    for key in ('cat','catrun1'):
        d=OUT/'mn4'
        paths=[d/('bank-'+key+'-1'+s) for s in ('','-aligned','-repeat')]
        original,aligned,final=map(read,paths)
        ref=original['tests']['00']
        assert all(x['synthetic'] for x in (original,aligned,final))
        for trial in (aligned,final):
            assert trial['fit']['count']==0
            for t in trial['tests'].values():
                assert (t['source'],t['rgb'])==(ref['source'],ref['rgb'])
        assert original['fit']['shift']==[-40,8] and original['fit']['count']>0
        controls[key]=dict(before=original['fit'],aligned=aligned['fit'],after=final['fit'])
    aligned,final=(read(OUT/'vrc6'/('bank-'+s)) for s in ('aligned','repeat'))
    assert aligned['synthetic'] and final['synthetic']
    ref=aligned['tests']['healthy']
    assert all(t['source']==ref['source'] for t in final['tests'].values())
    assert final['tests']['healthy']['rgb']==ref['rgb']
    a,b=aligned['fit'],final['fit']
    assert a['shift']==[0,24] and a['count']>b['count']>0 and b['first']==b['last']==48
    controls['akuma']=dict(before=a,after=b,register=final['tests']['inject']['bg1sc'])
    return controls


def summary():
    from receiver1458 import digest
    firmware={}
    for mode in ('debug','release'):
        data=(ARM/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        firmware[mode]=dict(bytes=len(data),sha256=digest(data))
    cases={key:summarize_slot(key) for key in TESTS}
    totals=dict(cases=len(cases),frames=sum(x['frames'] for x in cases.values()),
                old_ch1=sum(sum(x['old_ch1']) for x in cases.values()),
                new_ch1=sum(sum(x['new_ch1']) for x in cases.values()),
                new_ch4=sum(sum(x['new_ch4']) for x in cases.values()),
                max_line=max(max(x['lines']) for x in cases.values()),
                extra_vblanks={k:sum(x[k]['vblanks'][-1] for x in cases.values())
                               for k in ('combined','arm','receiver')})
    report=dict(firmware=firmware,cases=cases,totals=totals,synthetic_bank=bank_tests(),
                scope='Unpaced Mesen packet replay. CH misses and stale banks injected, not observed on console. '
                      'VBlank totals sum final cumulative ACK differences once per replay, not a frame rate.')
    (ROOT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(totals)
    for k,x in cases.items():print(k,x['combined'],x['arm'],x['receiver'])


if __name__=='__main__':
    if sys.argv[1:]!=['--summary']:
        for key in sys.argv[1:] or TESTS:run(key)
    if sys.argv[1:] in ([],['--summary']):summary()
