# SPDX-License-Identifier: MIT
"""Bind the unified mapper 195 trial to both tested ELF files and the 1316 inventory."""
import json
import shutil
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1317 import saves,IMAGE,routes
from check_nes_retail_return1054 import run
from check_tenchi1071 import inspect_plans
from package_boards1311 import image,passed,timing,decode,package_pair,sha
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from play_cart1117 import FRAMES
from prepare_cart1117 import CARTS,GAMES,rom
from prepare_boards1311 import REPO
from prepare_boards1317 import BASE,OUT,PRIOR,TREE
from test_boards1317 import CAP,scene

NAME=IMAGE.rsplit('/',1)[1]
OLD=BASE.parent.parent


def gameplay(arm,core,key):
    name,crc=GAMES[key]
    frame=FRAMES[key]
    for path,n in ((CAP,frame),(CAP/'following',frame+1)):
        assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
    events=struct.iter_unpack('<HHB',(CAP/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1])
    sel=0
    writes=[]
    for _,a,v in events:
        assert a>=0x6000
        if a&0xe001==0x8000:sel=v
        if a&0xe001==0x8001 and sel&7<6:writes.append(v)
    assert min(writes)<4<=max(writes)
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(CAP/'following'/(key+'.png'),core/'following'/(key+'.png'))
    reference=picture(core,key)
    replay=passed(core,'replay-1117-'+key,'replay normal=')
    assert replay.endswith('valid=1')
    parts=fields(key,OUT=core,edition=1117)
    samples=(s.split() for s in (core/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==reference==57344
    _,p,c,_=CARTS[name]
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    pattern=bytearray(pattern*(2 if c==17 else 1))
    pattern[:4096]=scene(key)[784:4880]
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    state=(core/(key+'-gameplay.bin')).read_bytes()
    previous=(OLD/(key+'-gameplay.bin')).read_bytes()
    history=json.loads((REPO/'analysis/nes-cart1117.json').read_bytes())
    assert sha(previous)==next(x['saved_sha256'] for x in history['gameplay_roundtrips'] if x['game']==key)
    assert state!=scene(key)
    # Mesen's initial WRAM may differ between runs. Account for every
    # difference with the archive and test both payloads when distinct.
    initial=scene(key)
    delta=[i for i,(a,b) in enumerate(zip(state,previous)) if a!=b]
    assert all(8976<=i<17168 and state[i]==initial[i] for i in delta),delta[:16]
    saves(arm,key,state)
    if state!=previous:saves(arm,key,previous)
    return dict(nmi=frame,crc32=f'{crc:08x}',ram_writes=sum(v<4 for v in writes),
                rom_writes=sum(v>=4 for v in writes),upper_selects=sum(v>=128 for v in writes),
                restore=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                spi=passed(core,key+'-checkpoint','cart SPI 2146 words each way'),
                saved_sha256=sha(state),saved_bytes=len(state),archived_save_equal=state==previous,
                changed_from_archive_at_seed=len(delta),battery_bytes=8192 if rom(key).read_bytes()[6]&2 else 0,
                slot_both_directions=True,planner=plans,replay=replay,reference_pixels=reference)


def paths(root):
    summary=(root/'board.sta.rpt').read_text(errors='replace').split('; Unconstrained Paths Summary')[1]
    rows={}
    for line in summary.split('; Clock Status Summary')[0].splitlines():
        cols=[v.strip() for v in line.split(';') if v.strip()]
        if len(cols)==3 and cols[1].isdigit() and cols[2].isdigit():
            rows[cols[0]]=list(map(int,cols[1:]))
    assert rows['Illegal Clocks']==rows['Unconstrained Clocks']==[0,0]
    return rows


def verify(arm,core,prior):
    report=dict(edition=1317,baseline=1316,arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((core/'verified.json').read_bytes()),profiles={},games={})
    assert all(report['fit'][k]==v for k,v in timing(core/'fit').items())
    out=core/TREE
    changes=[]
    for f in BASE.rglob('*'):
        if f.is_file():
            rel=f.relative_to(BASE)
            assert (out/rel).read_bytes()==(core/'fit/inputs'/rel).read_bytes()
            if f.read_bytes()!=(out/rel).read_bytes():changes.append(rel.as_posix())
    assert sorted(changes)==sorted(['nes_rom_spi.sv','nes_spi_boot.sv','nes_rom_boot.sv',
                                    'nes_rom_loader.sv','nes_source_epoch207.sv','nes_rom_physical.sv','cdc576.sdc','board.sdc'])
    report['rtl_changes']=sorted(changes)
    now=report['unconstrained_setup_hold']=paths(core/'fit')
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        for name,(board,p,c,_) in CARTS.items():
            original=OLD/('fit-e-'+name)
            assert decode(z.read('sd2snes/nes-'+name+'.bi3'))==(original/'board.rbf').read_bytes()
            compare=OUT/('original-'+name)
            assert (compare/'board.rbf').read_bytes()==(original/'board.rbf').read_bytes()
            assert (out/'board.sdc').read_bytes().startswith((original/'inputs/board.sdc').read_bytes())
            before=paths(compare)
            assert now.keys()==before.keys() and all(a<=b for k in now for a,b in zip(now[k],before[k])),(now,before)
            report['profiles'][name]=dict(board=board,prg=1<<p,chr=1<<c,
                prior_fit=timing(compare),prior_unconstrained=before,
                loader=passed(core,'loader-'+name,f'{TREE} {(1<<p)+(1<<c):08x}'))
    report['mixed']={k:passed(core,k,v) for k,v in [('registers-'+TREE,'MMC3 PRG mask'),
        ('snapshot','M9K snapshot'),('tile','mixed tile'),('irq','mixed MMC3 A12')]}
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    for key in GAMES:
        report['games'][key]=gameplay(arm,core,key)
        print('PASS',key,flush=True)
    report['scope']='Three gameplay checkpoints seeded from Mesen, RTL save and cold restore, linked ARM on collected frames. SPI and menu paths tested separately. Physical play, LCD/CRT output and FPS not measured.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1316.json').read_bytes())
    report=verify(arm,core,prior)
    retired={'nes-'+n+'.bi3' for n in CARTS}
    target=(set(prior['installed_images'])-retired)|{NAME}
    report['file_choices']={mode:routes(arm,mode,target) for mode in ('debug','release')}
    assert report['file_choices']['debug']==report['file_choices']['release']
    report['installed_images']=sorted(target)
    report['merged_images']={NAME:sorted(retired)}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=retired,target=target,filename=NAME,expected_count=63)
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            assert manifest['edition']==1317 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE,mx_v1=True)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|retired):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(set(hashes)|retired)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=3,
                                release_mock_overlay=3,missing_rejected_before_start=3)
    (REPO/'analysis/nes-boards1317.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['image','package']:
        if action=='image':image(arm,core,tree=TREE,filename=NAME)
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
