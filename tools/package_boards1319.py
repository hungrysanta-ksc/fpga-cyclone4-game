# SPDX-License-Identifier: MIT
"""Gate the combined MMC3/118 image against the two fitted originals."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1319 import saves,IMAGE,routes
from check_nes_retail_return1054 import run
from check_tenchi1071 import inspect_plans
from package_boards1311 import image,passed,timing,decode,package_pair,sha
from package_boards1317 import paths
from package_cart1113 import picture
import package_cart1138 as battery_check
from plan_cart1106 import fields,execute
from play_boards1319 import CAP,FRAMES,CARTS,GAMES,rom
from prepare_boards1311 import REPO,PROBES
from prepare_boards1319 import BASE,OUT,PRIOR,TREE
from test_boards1319 import scene

NAME=IMAGE.rsplit('/',1)[1]
OLD={'m4lc':BASE.parent,'txs':PROBES/'nes-cart1116/fit-txs'}


def gameplay(arm,core,key,*,edition=1319,previous=None,old_inputs=None,old_edition=None,
             CAP=CAP,FRAMES=FRAMES,CARTS=CARTS,GAMES=GAMES,rom=rom,saves=saves,scene=scene,
             picture=picture):
    name,crc=GAMES[key]
    frame=FRAMES[key]
    for path,n in ((CAP,frame),(CAP/'following',frame+1)):
        assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(CAP/'following'/(key+'.png'),core/'following'/(key+'.png'))
    reference=picture(core,key)
    replay=passed(core,f'replay-{edition}-'+key,'replay normal=')
    assert replay.endswith('valid=1')
    parts=fields(key,OUT=core,edition=edition)
    samples=(s.split() for s in (core/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==reference==57344
    _,p,c,_=CARTS[name]
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    state=(core/(key+'-gameplay.bin')).read_bytes()
    assert len(state)==21264 and state!=scene(key)
    if previous is None:
        previous=core/'legacy'
        old_inputs=(OLD[name]/'inputs',previous/name)
    if old_edition is not None:
        assert parts==fields(key,OUT=previous,edition=old_edition)
    original,baseline=old_inputs
    for f in original.rglob('*'):
        if f.is_file():
            other=(baseline/f.relative_to(original)).read_bytes()
            if old_edition==1319 and f.name=='board.sdc':
                assert f.read_bytes().startswith(other)
            else:
                assert f.read_bytes()==other
    assert (previous/(key+'-gameplay.bin')).read_bytes()==state
    pins=(core/(key+'-pins.txt')).read_bytes()
    assert pins==(previous/(key+'-pins.txt')).read_bytes()
    restore=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
    assert passed(previous,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')==restore
    saves(arm,key,state)
    battery={}
    if rom(key).read_bytes()[6]&2:
        # When the NMI precedes the first in-game save, exercise the full
        # RAM address range with a separate pattern. Never edit the slot.
        test=state if len(set(state[-8192:]))>1 else bytes((i^(i>>8))&255 for i in range(8192))
        with patch.multiple(battery_check,OUT=arm,GAMES=GAMES,CARTS=CARTS,rom=rom):
            for mode in ('debug','release'):
                battery[mode]=battery_check.battery(key,mode,test)
                assert battery[mode]==sha(test[-8192:])
        battery['pattern']=test!=state
    return dict(nmi=frame,crc32=f'{crc:08x}',restore=restore,
                spi=passed(core,key+'-checkpoint','cart SPI 2658 words each way'),
                saved_sha256=sha(state),saved_bytes=len(state),same_legacy_save=True,
                slot_both_directions=True,planner=plans,replay=replay,reference_pixels=reference,
                same_legacy_cycles_and_pins=True,samples=len(pins.splitlines()),battery=battery)


def verify(arm,final,prior):
    core=arm
    report=dict(edition=1319,baseline=1317,arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((final/'verified.json').read_bytes()),profiles={},games={},
                core_trial=core.name,final_trial=final.name)
    assert all(report['fit'][k]==v for k,v in timing(final/'fit').items())
    out=final/TREE
    changes=[]
    for f in BASE.rglob('*'):
        if f.is_file():
            rel=f.relative_to(BASE)
            data=(out/rel).read_bytes()
            assert data==(final/'fit/inputs'/rel).read_bytes()
            if rel.as_posix()!='board.sdc':
                assert data==(core/TREE/rel).read_bytes()
            if f.read_bytes()!=data:changes.append(rel.as_posix())
    assert sorted(changes)==sorted(['nes_rom_spi.sv','nes_spi_boot.sv','nes_live_joint.sv',
                                    'nes_probe.sv','cart_nrom.sv','board.sdc'])
    report['rtl_changes']=sorted(changes)
    now=report['unconstrained_setup_hold']=paths(final/'fit')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        for name,(board,p,c,_) in CARTS.items():
            original=OLD[name]
            assert decode(z.read('sd2snes/nes-'+name+'.bi3'))==(original/'board.rbf').read_bytes()
            compare=OUT/('original-'+name)
            assert (compare/'board.rbf').read_bytes()==(original/'board.rbf').read_bytes()
            assert (out/'board.sdc').read_bytes().startswith((original/'inputs/board.sdc').read_bytes())
            before=paths(compare)
            assert now.keys()==before.keys() and all(a<=b for k in now for a,b in zip(now[k],before[k])),(now,before)
            report['profiles'][name]=dict(board=board,prg=1<<p,chr=1<<c,
                prior_fit=timing(compare),prior_unconstrained=before,
                loader=passed(core,'loader-'+name,f'{TREE} {(1<<p)+(1<<c):08x}'))
            report['profiles'][name]['registers']=passed(core,'registers-'+name,'MMC3 PRG mask')
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    for key in GAMES:
        report['games'][key]=gameplay(arm,core,key)
        print('PASS',key,flush=True)
    report['scope']='Four post-start NMIs from Mesen. Original and shared RTL, save and cold restore, linked ARM on captured frames. SPI and menu tested separately. No physical FPS or final display ACK measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1317.json').read_bytes())
    report=verify(arm,core,prior)
    retired={'nes-'+n+'.bi3' for n in CARTS}
    target=(set(prior['installed_images'])-retired)|{NAME}
    report['file_choices']={mode:routes(arm,mode,target) for mode in ('debug','release')}
    assert report['file_choices']['debug']==report['file_choices']['release']
    report['installed_images']=sorted(target)
    report['merged_images']={NAME:sorted(retired)}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=retired,target=target,filename=NAME,expected_count=62)
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            assert manifest['edition']==1319 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE,mt_v1=True)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|retired):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(set(hashes)|retired)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1319.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['image','package']:
        if action=='image':image(arm,core,tree=TREE,filename=NAME)
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
