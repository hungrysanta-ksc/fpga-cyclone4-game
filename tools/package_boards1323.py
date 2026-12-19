# SPDX-License-Identifier: MIT
"""Verify the merged Bandai image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1323 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields,execute
from package_cart1113 import compare_picture
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1323 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR
from play_boards1323 import CARTS,GAMES,rom,CAP


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1322.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    for small in (False,True):
        for addr in range(1<<20):
            assert (addr<(0x60000 if small else 0x80000))==(
                not addr>>19 and not (small and (addr>>17)&3==3))
    report=dict(edition=1323,baseline=1322,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,address_cases=2<<20,
                saves=json.loads((arm/'slot-checks.json').read_bytes()))
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def picture(arm,root,key):
    target=root/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(CAP/'following'/target.name,target)
    n,diff=compare_picture(root,key)
    assert n==57344 and not diff,(key,len(diff),diff[:4])
    capture=passed(root,'replay-1323-'+key,'replay normal=')
    assert capture.endswith('valid=1'),capture
    parts=fields(key,OUT=root,edition=1323)
    samples=map(bytes.split,(root/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(parts[4])==224
    offset=16+(1<<CARTS[GAMES[key][0]][1])
    plans={}
    for mode in ('debug','release'):
        delta=[]
        hook=inspect_plans({key:pixels},rom(key).read_bytes()[offset:],explicit_alt=True,differences=delta)
        r=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        print(key,mode,r,delta[:4],flush=True)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0 and not delta
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(pixels=n,reference_diff=0,arm=plans,capture=capture)


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    report['references']={}
    for suffix,original in [('small',SMALL),('large',LARGE)]:
        ref=OUT/('ref-'+suffix)
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        assert paths(ref)==report['unconstrained_setup_hold'] and ports(ref)==ports(core/'fit')
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                                          same_unconstrained_counts_and_ports=True)
    report['cases']={}
    for key,(name,_) in GAMES.items():
        _,p,c,_=CARTS[name]
        data=(core/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][key]['legacy_payload'],key
        report['cases'][key]=dict(
            loader=passed(core,'loader-'+name,f'{TREE} {(1<<p)+(1<<c):08x}'),
            registers=passed(core,'registers-'+name,'Bandai 16 PRG'),
            layout=passed(core,'layout-'+name,f'256 mixed layouts, {c-10} bit banks'),
            serial=passed(core,'registers-'+name,'ROM boot'),
            save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
            spi=passed(core,key+'-checkpoint','cart SPI 2658 words each way'),
            picture=picture(arm,core,key))
    report['scope']='Gameplay NMI checkpoints, SPI, ARM and menu tested separately. No physical FPS measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1322.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=59)
    installed={}
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            installed[mode]=set(hashes)
            assert manifest['edition']==1323 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    assert installed['debug']==installed['release']
    files=installed['release']
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (files,files|RETIRED):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1323.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in GAMES:
            picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
