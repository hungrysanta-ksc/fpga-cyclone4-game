# SPDX-License-Identifier: MIT
"""Check drained starts, D2 reasons and fine CHR updates. Package only the verified link."""
from prepare_fps1386 import TREE, OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import finish,sha,json

from package_boards1311 import passed
from package_nes_kirby1027 import timing
from package_boards1317 import paths

def check_board(root,r):
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv','nes_native_spi165.sv','nes_input_times1035.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'shared-snapshot-'+family,'M9K'),passed(root,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    for k in ('mxr','192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
            r['guards'].append(passed(root,f'clean-{k}-{phase}','clean1386'))
    for k,t in [('dots','dots1375'),('timing','timing1386'),('groups','groups1386'),
                ('groups-sh2u','groups1386'),('epoch','epoch1379'),('d1','input1380')]:
        r['guards'].append(passed(root,k,t))
    assert 'PASS wire' in (root/'job.log').read_text(errors='replace')
    r['d1']={k:len(v) for k,v in load(root/'d1.json').items()}
    assert r['d1']==dict(u2867=18,u2870=19,u2873=18)

def load(path):
    return json.loads(path.read_bytes())

def package(trial,job,folder):
    root=OUT/job
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1385.json')
    hw=load(REPO/'analysis/nes-hardware1385.json')
    r=dict(edition=1386,archives={},hardware1385=hw['hardware1385'],hardware1386=None,
           build=dict(arm=trial,board=job,baseline=1382),
           scope='Questa SPI/receipt/gate checks and three sampled generation sequences, linked ARM synthetic peer. No physical FPS claim.')
    for k in ('windows','focus','checks','timer','fat','loan','banks','pixels-debug','pixels-release','cross','equal','samples','scene'):
        r[k]=load(arm/(k+'.json'))
    for key,ref,count in (('scene','prior',2),('samples','previous',5)):
        assert len(r[key])==count
        for name,case in r[key].items():
            assert case['debug']==case['release']
            assert case['debug']['screen']==case[ref]['screen']
            assert case['debug']['reconstructed_mismatches']==(41 if name=='u2940' else 0)
    assert r['checks']['release']['sha256']==load(REPO/'analysis/nes-fps1382.json')['archives']['release']['flash_sha256']
    for row in r['windows'].values():assert row['base']==row['debug']==row['release']
    for row in r['equal'].values():assert row['base']==row[trial+'debug']==row[trial+'release']
    assert set(r['windows'])=={'2779','2873'}
    assert [r['focus'][i]['generation'] for i in ('8','9')]==[2,3]
    from hardware_fps1386 import windows
    from pathlib import Path
    r['old_windows']={v:windows(Path(folder),v) for v in (1382,1385)}
    writes=load(LAST/'capture/writes.json')
    r['trace_samples']={f:[w for w in writes if w[0]==f] for f in (1466,2782,2876,2871)}
    assert all(len(rows)==32 for rows in r['trace_samples'].values())
    r['verified']=load(root/'verified.json')
    check_board(root,r)
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    r['replays']={}
    for end in (-1470,2779,2873):
        a=r['replays'][end]=load(arm/f'replay{end}.json')
        base=a['page']
        fine=a['fine']
        for method in ('page','fine'):
            assert [v['visible'] for v in a[method]['rows']]==[v['visible'] for v in a['full']['rows']]
            assert len(a[method]['bus'])==4
        assert fine['rows'][-1]['bg']<=base['rows'][-1]['bg']
        for old,new in zip(base['bus'],fine['bus'],strict=True):
            assert new['mode']==old['mode'] and new['ready']==old['ready']
            assert new['stats']['e8']<=old['stats']['e8']
            if end!=2779:
                assert new['queries']['repeat']<old['queries']['repeat'] and new['seal']<old['seal']
            else:assert new['output']==old['output']
            assert new['display']['vb']<=old['display']['vb']
            if end==-1470 and new['ready']==14000:
                assert (old['display']['vb'],new['display']['vb'])==(4,2)
            if end==2873:assert new['display']['ack_interval_ms']<old['display']['ack_interval_ms']
    for name,case in r['cross'].items():
        if name=='scroll':continue
        for mode in ('debug','release'):
            assert case[mode]['plan']==case['before']['plan']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1386.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,root,out,guide,previous,OUT.parent/'nes-window1380',LAST,prior_board=LAST/'fit02',unchanged_release=True)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1386.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(*sys.argv[1:])
