# SPDX-License-Identifier: MIT
"""Verify the merged AxROM/UxROM image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1340 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1340 import TREE,AX,UX,NAME,REPO,OUT,PRIOR,BASE
from play_boards1340 import CARTS,GAMES,rom,CAP,SCENES,FRAMES,chip
from test_boards1340 import scene


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1339.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(UX/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1340,baseline=1339,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,
                recent=json.loads((arm/'recent.json').read_bytes()))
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
    game=SCENES[key]
    data=(root/(key+'-gameplay.bin')).read_bytes()
    name,crc=GAMES[game]
    assert len(data)==21264
    pattern=data[784:8976]
    from test_cart1102 import seed
    assert pattern==seed(key,OUT=CAP/'following')[784:8976]
    result=render(root,key,1340,arm,{name:chip(game)},(name,crc),pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    if result['status']=='reference_diff':
        from package_cart1113 import compare_picture
        # Compare the full color raster to the original core on the same input.
        other=OUT/'cross'
        (other/'following').mkdir(exist_ok=True)
        shutil.copyfile(target,other/'following'/target.name)
        rows=(root/(key+'-pins.txt')).read_bytes().splitlines()
        ref=(other/(key+'-pins.txt')).read_bytes().splitlines()
        passed(other,key,'pin capture')
        assert len(rows)==len(ref)==77151
        assert all(a.split()[2:]==b.split()[2:] for a,b in zip(rows,ref))
        assert compare_picture(root,key)==compare_picture(other,key)
        result['legacy_raster_identical']=True
    else:assert result['status']=='match'
    assert result['plans']['debug']==result['plans']['release']
    for plan in result['plans'].values():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def check_count():
    # Exhaust the one-hot phases and control inputs used by count_update.
    from itertools import product
    tested=0
    for phase in range(16):
        for reset,blocked,fault,begin,end,start,stop,valid,fast,terminal in product((0,1),repeat=10):
            if blocked:begin=end=start=valid=0
            quiet=not (begin or end or start)
            clear=stop and quiet and phase in (0,4,1,7,8)
            admit=begin and not (end or start or stop or valid) and phase in (0,4)
            advance=phase==8 and terminal and not stop and quiet
            enabled=reset or (not fault and (clear or admit or advance))
            increment=not reset and phase==8 and not stop
            if enabled and not increment:
                assert bool(admit and fast and not reset)==bool(not stop and fast and not reset)
            ir_bad=end or (begin and (start or stop or valid)) or (start and (stop or valid))
            was=not fault and ((phase==4 and not ir_bad and not stop and not begin and start)
                                or (phase==5 and quiet and not stop and not valid))
            now=not fault and not stop and ((phase==4 and not blocked and start and not (begin or valid or end))
                                            or (phase==5 and (blocked or not (begin or valid or end or start))))
            assert bool(was)==bool(now)
            tested+=1
    for total in (32768,65536,131072,262144,524288):
        for high in range(32):
            for lo in (0,32767):
                assert (high < total>>15)==(((high<<15)|lo) < total)
    return tested


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    report['saves']=json.loads((arm/'slot-checks.json').read_bytes())
    report['references']={}
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins),
        scope='Register to pin paths. External I/O is not fully constrained.')
    for suffix,original,ref in [('m7',AX,OUT/'ref-m7'),('unh',UX,OUT/'ref-unh')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        assert ports(core/'fit')==ports(ref)
        extra=final_pins-endpoints(ref)
        assert report['unconstrained_setup_hold']==old
        assert not endpoints(ref)-final_pins and not extra
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    additional_samples=sorted(extra),unconstrained_setup_hold=old)
    assert (core/TREE/'sink-program.hex').read_bytes()==(UX/'sink-program.hex').read_bytes()
    play=OUT/'trial01'
    diff=[f.relative_to(core/TREE).as_posix() for f in (core/TREE).rglob('*') if f.is_file()
          and f.read_bytes()!=(play/TREE/f.relative_to(core/TREE)).read_bytes()]
    assert sorted(diff)==['nes_plan_spi200.sv','nes_rom_boot.sv','nes_rom_loader.sv','nes_source_epoch207.sv']
    report['count_truth_table']=check_count()
    report['selector']=passed(core,'selector','256 SPI commands')
    report['modes']={name:passed(core,'boot-'+name,'1340 debug and fast boot') for name in CARTS}
    report['boundary']=passed(core,'boundary','dual-clock geometry 68')
    report['registers']=passed(core,'registers','17 modes 4352')
    report['epoch']=passed(core,'epoch','serial exhaustion')
    report['cases']={}
    report['streams']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,play,key))
        pins=(play/(key+'-pins.txt')).read_bytes()
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        assert info['pin_samples']==77151 and info['picture']['pin_sha256']==sha(pins)
        assert frame==FRAMES[key]
        data=(play/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(play,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    spi=passed(play,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
        trace=json.loads((OUT/'streams/report.json').read_bytes())[game]
        message=passed(core,'stream-'+game,'latch stream')
        assert message==f"PASS latch stream frames=7212 writes={trace['writes']}"
        report['streams'][game]=dict(**trace,reset=passed(play,'cold-'+game,'reset vector and 256 ROM reads'))

        acknowledgements={}
        for mode in ('debug','release'):
            for profile in ('unified','legacy'):
                key=mode+'-'+profile
                lines=(play/'cpu'/game/key/'events').read_text().splitlines()
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [generation for clock,line,generation in final]==[1,2,3]
                assert all(225<=line<=261 for clock,line,generation in final)
                # These are ACK times, including cold forced blank, not first PPU writes.
                acknowledgements[key]=[line for clock,line,generation in final]
                if profile=='unified':
                    reference=final
                if profile=='legacy':
                    if game!='toads':assert reference==final
                    else:assert [x[1] for x in reference]==[x[1] for x in final]
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        report['streams'][game].update(final_ack_lines=acknowledgements,
              cpu=json.loads((play/(game+'-cpu.json')).read_bytes()))
    report['scope']=('Database-disabled Mesen PRG latches over 7212 frames per cartridge. Five partial NMI conversions, '
                     'gameplay/STOP/restore and capture using trial01 (same files as final board except loader count, epoch and SPI command selector, '
                     'outside this bench). Final loader separately tested on trial02, skipping middle writes. '
                     'Three generations on each linked ARM and embedded 65816 program with SPI model and fixture tiles. '
                     'Legacy m7 uses a different menu program. Separate menu/FAT tests. No hardware FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1339.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    baseline=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=44)
    installed={}
    profiles={}
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            assert z.testzip() is None
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            profiles[mode]={k:hashes[k] for k in target}
            size=sum(z.getinfo('sd2snes/'+k).file_size for k in target)
            assert size==entry['image_bytes'] and entry['saved_bytes']==report['storage']['saved_bytes']
            report['storage']['by_mode'][mode]=dict(board_bytes=size,saved_vs_1310=baseline[mode]['image_bytes']-size)
            with ZipFile(PRIOR/'handoff'/prior['archives'][mode]['zip']) as old_zip:
                base=json.loads(old_zip.read('manifest.json'))['files']
                assert all(hashes[k]==base[k] for k in target-{NAME})
            assert hashes[NAME]==report['fit']['image_sha256']
            assert all(sha(z.read('sd2snes/'+k))==v for k,v in hashes.items())
            installed[mode]=set(hashes)
            assert manifest['edition']==1340 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    assert installed['debug']==installed['release']
    differences=sorted(k for k in target if profiles['debug'][k]!=profiles['release'][k])
    assert differences==['nes-chrram.bi3']
    report['unchanged_profile_differences']=differences
    files=installed['release']
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (files,files|RETIRED):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    assert report['edition']==1340 and prior['edition']==1339
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
