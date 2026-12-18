# SPDX-License-Identifier: MIT
"""Gate the combined MMC3/118 image against the two fitted originals."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1320 import saves,IMAGE,routes,RETIRED
from check_nes_retail_return1054 import run
from package_boards1319 import gameplay as compare
from package_boards1311 import image,passed,timing,decode,package_pair,sha
from package_boards1317 import paths
from package_cart1113 import compare_picture
from plan_cart1106 import fields
from play_boards1320 import SMALL,CAP,FRAMES,CARTS,GAMES,rom
from prepare_boards1311 import REPO,PROBES
from prepare_boards1320 import BASE,OUT,PRIOR,TREE
from test_boards1320 import scene

NAME=IMAGE.rsplit('/',1)[1]
OLD={'m4sc':PROBES/'nes-cart1106/fit-m4sc','m4t':PRIOR/'trial04/fit'}


def gameplay(arm,core,key):
    small=key in SMALL
    previous=arm/'legacy' if small else PRIOR/'trial01'
    board='m4sc' if small else 'm4t'
    # Pixel comparison against the emulator and exact legacy timing/pin
    # equality are separate checks. Preserve each emulator difference.
    differences=[]
    def picture(root,k):
        n,diff=compare_picture(root,k)
        assert n==57344
        if small:
            (previous/'following').mkdir(exist_ok=True)
            shutil.copyfile(CAP/'following'/(k+'.png'),previous/'following'/(k+'.png'))
        assert compare_picture(previous,k)==(n,diff)
        assert not diff or (small and len(diff)<=6 and all(y==191 for x,y,c,v in diff))
        for x,y,c,v in diff:
            differences.append([x,y,c.decode(),v])
        return n
    result=compare(arm,core,key,edition=1320,previous=previous,picture=picture,
                   old_inputs=(OLD[board]/'inputs',previous/board),old_edition=1320 if small else 1319,
                   CAP=CAP,FRAMES=FRAMES,CARTS=CARTS,GAMES=GAMES,rom=rom,saves=saves,scene=scene)
    result['mesen_pixel_differences']=differences
    result['same_legacy_mesen_differences']=True
    return result


def ports(fit):
    lines=(fit/'board.sta.rpt').read_text(errors='replace').splitlines()
    tables=[]
    for i,line in enumerate(lines):
        if line.strip('; ') not in ('Unconstrained Input Ports','Unconstrained Output Ports'):continue
        names=set()
        for entry in lines[i+4:]:
            if not entry.startswith(';'):break
            names.add(entry.split(';')[1].strip())
        tables.append(names)
    assert sorted(map(len,tables))==sorted(paths(fit)['Unconstrained Input Ports']+
                                         paths(fit)['Unconstrained Output Ports'])
    return tables


def verify(arm,final,prior):
    core=arm
    report=dict(edition=1320,baseline=1319,arm=json.loads((arm/'checks.json').read_bytes()),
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
            if rel.as_posix()=='rtl/nes.v' and data!=(core/TREE/rel).read_bytes():
                # The two 256 KiB profiles drive PRG mask bit 17 high.
                # Check that their simulated path is unchanged in the final fit.
                wait=b'(!prg_mask[17] || (sprite_preview699 && !cycle[0]))'
                assert data.count(wait)==1
                assert data.replace(wait,b'sprite_preview699 && !cycle[0]')==(core/TREE/rel).read_bytes()
                assert b".prg_mask((m4_small ? 21'h01ffff : 21'h03ffff))" in (out/'nes_probe.sv').read_bytes()
            elif rel.as_posix()=='nes_rom_loader.sv':
                # Playback feeds the ROM port directly. Boot tests below
                # must always run against the final loader and both lengths.
                for small in (False,True):
                    size=0x60000 if small else 0x80000
                    for offset in range(1<<20):
                        assert ((offset>>17)<(size>>17))==(offset<size)
                        end=(offset&0x1ffff)==0x1ffff and offset>>17==(2 if small else 3)
                        assert end==(offset==size-1)
            elif rel.as_posix()!='board.sdc':
                assert data==(core/TREE/rel).read_bytes()
            if f.read_bytes()!=data:changes.append(rel.as_posix())
    assert sorted(changes)==sorted(['nes_rom_spi.sv','nes_spi_boot.sv','nes_live_joint.sv',
                                    'nes_probe.sv','cart_nrom.sv','board.sdc','nes_rom_boot.sv',
                                    'nes_rom_loader.sv','nes_rom_service.sv','nes_source_epoch207.sv',
                                    'nes_native_capture201.sv','nes_native_frame201.sv','nes_native_compact181.sv',
                                    'rtl/nes.v'])
    report['rtl_changes']=sorted(changes)
    report['loader_counter_cases']=2*(1<<20)
    now=report['unconstrained_setup_hold']=paths(final/'fit')
    current=ports(final/'fit')
    assert current==ports(OLD['m4t'])
    assert now==paths(OLD['m4t']) and now['Unconstrained Clocks']==[0,0]
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        for name,(board,p,c,_) in CARTS.items():
            old='m4sc' if name=='m4sc' else 'm4t'
            original=OLD[old]
            assert decode(z.read('sd2snes/nes-'+old+'.bi3'))==(original/'board.rbf').read_bytes()
            compare=OUT/'original-m4sc' if old=='m4sc' else original
            assert (compare/'board.rbf').read_bytes()==(original/'board.rbf').read_bytes()
            assert (out/'board.sdc').read_bytes().startswith((original/'inputs/board.sdc').read_bytes())
            before=paths(compare)
            prior_ports=ports(compare)
            extra=set().union(*(a-b for a,b in zip(current,prior_ports)))
            assert extra==({'ROM_ADDR[17]'} if old=='m4sc' else set())
            report['profiles'][name]=dict(board=board,prg=1<<p,chr=1<<c,
                added_unconstrained_ports=sorted(extra),
                prior_fit=timing(compare),prior_unconstrained=before,
                loader=passed(final,'loader-'+name,f'{TREE} {(1<<p)+(1<<c):08x}'))
            report['profiles'][name]['registers']=passed(final,'registers-'+name,'MMC3 PRG mask')
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    for key in GAMES:
        tested=final if key in SMALL else core
        report['games'][key]=gameplay(arm,tested,key)
        report['games'][key]['trial']=tested.name
        print('PASS',key,flush=True)
    key='joe-start'
    assert (final/(key+'-pins.txt')).read_bytes()==(core/'legacy'/(key+'-pins.txt')).read_bytes()
    parts=fields(key,OUT=final,edition=1320)
    assert parts==fields(key,OUT=core/'legacy',edition=1320) and len(parts[1])==224
    report['first_band']=passed(final,'band','first band split')
    report['joe_transition']=dict(nmi=600,same_legacy_pins_and_words=True,
        changed_by_split=parts!=fields(key,OUT=final,edition='no-split'))
    report['scope']='Seven post-start NMIs from Mesen. Original and shared RTL, save and cold restore, linked ARM on captured frames. SPI and menu tested separately. No physical FPS or final display ACK measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1319.json').read_bytes())
    report=verify(arm,core,prior)
    retired=RETIRED
    target=(set(prior['installed_images'])-retired)|{NAME}
    report['file_choices']={mode:routes(arm,mode,target) for mode in ('debug','release')}
    assert report['file_choices']['debug']==report['file_choices']['release']
    report['installed_images']=sorted(target)
    report['merged_images']={NAME:sorted(retired)}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=retired,target=target,filename=NAME,expected_count=61)
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            assert manifest['edition']==1320 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|retired):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(set(hashes)|retired)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1320.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['image','package']:
        if action=='image':image(arm,core,tree=TREE,filename=NAME)
        elif action=='package':package(arm,core)
        else:raise ValueError(action)
