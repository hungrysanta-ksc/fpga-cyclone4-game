# SPDX-License-Identifier: MIT
"""Check paired dirty CHR starts and signed diagnostics. Package only the verified link."""
from prepare_fps1385 import TREE, OUT,LAST,BASE,RTL,NAME,REPO,sys
from package_fps1381 import finish,sha,json

from package_boards1311 import passed
from package_nes_kirby1027 import timing
from package_boards1317 import paths
import re

def check_board(root,r):
    fit=r['verified']
    assert all(fit[k]==v for k,v in timing(root/'fit').items())
    assert fit['rbf_sha256']==sha((root/'fit/board.rbf').read_bytes())
    assert fit['LAB']<=963 and fit['M9K']<=56 and fit['STA_checks']==57 and fit['min_slack_ns']>0
    assert fit['image_sha256']==sha((root/NAME).read_bytes())
    r['unconstrained']=paths(root/'fit')
    assert r['unconstrained']==paths(RTL/'fit')
    for rel in ('nes_native_capture201.sv','nes_checkpoint_memory.sv','nes_live_joint.sv','nes_chr_snapshot.sv','nes_plan_batch206.sv','nes_capture_lease201.sv','nes_native_export203.sv'):
        assert (root/TREE/rel).read_bytes()==(root/'fit/inputs'/rel).read_bytes()
    r['guards']=[passed(root,'checkpoint','cart SPI'),passed(root,'boundary','dual-clock')]
    for family in ('192','mx195','mx195s'):
        r['guards']+=[passed(root,'shared-snapshot-'+family,'M9K'),passed(root,'shared-tile-'+family,'mixed tile')]
        r['guards']+=[passed(root,'snapshot-'+family,'M9K'),passed(root,'tile-'+family,'mixed tile')]
    for k in ('mxr','mxr192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'mask-pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
            r['guards'].append(passed(root,f'pages-{k}-{phase}',f'export1372 early=1 phase={phase}'))
    r['guards'].append(passed(root,'dots','dots1375'))
    for k in ('mxr','192','191','sh2u'):
        for phase in (1,2):
            r['guards'].append(passed(root,f'dirty-{k}-{phase}','dirty1385'))
            r['guards'].append(passed(root,f'overlap-{k}-{phase}','overlap1375'))

    r['guards'].extend([passed(root,'epoch','epoch1379'),passed(root,'tail','tail1379')])
    log=(root/'tail-vsim.log').read_text(errors='replace')
    r['tail']=[list(map(int,x)) for x in re.findall(r'SUMMARY scene=(\d+) phase=(\d+) v=(\d+) starts=2 drops=(\d+) abort=-?\d+ restart=(\d+)',log)]
    assert sorted(r['tail'])==sorted([s,p,k,int(k!=1379),1082680] for s in range(2) for p in range(2) for k in range(1378,1381))


    for key in ('timing','defer'):
        r['guards'].append(passed(root,key,key+'1385'))
    pairs=re.findall(r'PAIR frame=(\d+) offset=(-?\d+) gates_saved=(\d+) bytes=4096',(root/'defer-vsim.log').read_text(errors='replace'))
    r['paired']=[list(map(int,x)) for x in pairs]
    assert sorted(r['paired'])==[[s,o,int(o>0)] for s in range(3) for o in (-4098,20000,140000)]

def load(path):
    return json.loads(path.read_bytes())

def package(trial,job,folder):
    root=OUT/job
    arm=OUT/trial
    previous=load(REPO/'analysis/nes-fps1384.json')
    hw=load(REPO/'analysis/nes-hardware1384.json')
    r=dict(edition=1385,archives={},hardware1384=hw['hardware1384'],hardware1385=None,
           build=dict(arm=trial,board=job,baseline=1382),
           scope='Questa replay with swept END offsets, linked ARM synthetic peer. No physical FPS claim.')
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
    from hardware_fps1385 import windows
    from pathlib import Path
    r['old_windows']={v:windows(Path(folder),v) for v in (1382,1384)}
    writes=load(OUT/'capture/writes.json')
    r['trace_samples']={f:[w for w in writes if w[0]==f] for f in (1466,2782,2876)}
    assert all(len(rows)==32 for rows in r['trace_samples'].values())
    r['verified']=load(root/'verified.json')
    check_board(root,r)
    assert r['verified']['image_sha256']==sha((root/NAME).read_bytes())
    for case in r['banks'].values():
        for a,b,c in zip(case['before'],case['after'],case['full'],strict=True):
            assert a['visible']==b['visible']==c['visible']
    out=OUT/'handoff'
    out.mkdir(exist_ok=True)
    guide=(REPO/'docs/nes-fps1385.ko.md').read_text(encoding='utf8').encode('utf-8-sig')
    finish(r,arm,root,out,guide,previous,OUT.parent/'nes-window1380',LAST,prior_board=RTL)
    (out/'README-KO.txt').write_bytes(guide)
    (REPO/'analysis/nes-fps1385.json').write_bytes((json.dumps(r,indent=2)+'\n').encode())
    print(r['archives'])

if __name__=='__main__':package(*sys.argv[1:])
