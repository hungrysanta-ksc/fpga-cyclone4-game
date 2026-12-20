# SPDX-License-Identifier: MIT
"""Verify the merged MMC5 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1338 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1338 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR
from play_boards1338 import CARTS,GAMES,rom,CAP,SCENES,FRAMES
from test_cart1102 import seed


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1337.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1338,baseline=1337,arm_trial=arm.name,core_trial=core.name,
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


def picture(arm,root,key,source=CAP):
    target=root/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(source/'following'/target.name,target)
    game=SCENES[key]
    chip=GAMES[game]
    # Read CHR at the RTL checkpoint. The reference emulator can already
    # have replaced glyphs for a new menu at the next NMI.
    pattern=seed(key,OUT=source)[1800:9992]
    if source!=CAP:
        assert seed(key,OUT=source/'following')[1800:9992]==pattern
    elif root.name!='cross':
        assert (root/(key+'-gameplay.bin')).read_bytes()[1800:9992]==pattern
    assert len(pattern)==1<<CARTS[chip[0]][2]
    result=render(root,key,1338,arm,CARTS,chip,pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    # Keep Mesen deviations visible. Only approve an identical legacy
    # trace, including the pixel coordinates, beam times and CHR bus.
    assert result['status'] in ('match','reference_diff')
    assert result['plans']['debug']==result['plans']['release']
    for mode,plan in result['plans'].items():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    report['saves']=json.loads((arm/'slot-checks.json').read_bytes())
    report['references']={}
    retail=LARGE.parent.parent/'route-retail-m5/inputs'
    diag_files=sorted(f.relative_to(LARGE).as_posix() for f in LARGE.rglob('*')
                      if f.is_file() and f.read_bytes()!=(retail/f.relative_to(LARGE)).read_bytes())
    assert diag_files==['fxpak_nes_screen137_top.sv','nes_display1010.sv','nes_screen_status151.sv']
    report['m5_debug_vs_retail']=diag_files
    assert not set(diag_files).intersection(report['rtl_changes'])
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins),
        scope='Sampled register to pin paths. External I/O is not fully constrained.')
    for suffix,original,ref in [('m5',LARGE,OUT/'ref-m5'),('m5s',SMALL,OUT/'ref-m5s'),
            ('retail-m5',retail,OUT/'ref-retail-m5')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        delta=final_pins-endpoints(ref)
        removed=endpoints(ref)-final_pins
        assert not removed
        assert len((ref/'sram.tsv').read_text().splitlines())==1+report['fit']['sram_pin_paths']
        if suffix=='retail-m5':
            # Match the existing debug pad monitor, including the PPU write strobe.
            pad={'SNES_PAWR_IN'}|{f'SNES_PA_IN[{i}]' for i in range(8)}
            for i,(new,prior) in enumerate(zip(ports(core/'fit'),ports(ref))):
                assert new==prior|(pad if i%2==0 else set())
            assert len(delta)==4 and {r.split()[-1] for r in delta}=={'SPI_MISO','SNES_DATA[7]'}
            assert all('nes_plan_spi200:endpoint|command[1]' in r for r in delta)
            report['output_probe']['pad_inputs_vs_retail_m5']=sorted(pad)
        else:
            assert ports(core/'fit')==ports(ref) and report['unconstrained_setup_hold']==old and not delta
        assert (original/'sink-program.hex').read_bytes()==(core/TREE/'sink-program.hex').read_bytes()
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    new_sampled_pairs=len(delta),additional_samples=sorted(delta),
                    replaced_samples=sorted(removed),unconstrained_setup_hold=old)
    assert (core/TREE/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    report['rtl_trial']=core.name
    report['modes']={}
    for name in CARTS:
        report['modes'][name]=dict(loader=passed(core,'boot-'+name,'1338 debug and fast boot'),
                                   registers=passed(core,'registers-'+name,'MMC5 vector'))
    cross=OUT/'cross'
    report['cases']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,core,key))
        passed(cross,key,'pin capture')
        pins=(core/(key+'-pins.txt')).read_bytes()
        other=(cross/(key+'-pins.txt')).read_bytes()
        assert pins==other
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        assert info['pin_samples']==77151
        before=picture(arm,cross,key)
        assert before['pin_sha256']==sha(other) and info['picture']['pin_sha256']==sha(pins)
        assert before==dict(info['picture'],pin_sha256=sha(other))
        info['legacy_pin_sha256']=sha(other)
        info['common_pins_identical']=True
        info['legacy_reference_diff']=before['reference_diff']
        info['new_pixel_differences_vs_original']=0
        before_chr=seed(key,OUT=CAP)[1800:9992]
        after_chr=seed(key,OUT=CAP/'following')[1800:9992]
        info['separate_run_reference_chr_bytes_changed']=sum(a!=b for a,b in zip(before_chr,after_chr))
        assert frame==FRAMES[key]
        data=(core/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    admission=passed(core,'admit-'+key,'1338 live capture'),
                    spi=passed(core,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
    pair=core/'paired'
    for path in (core/TREE).rglob('*'):
        if path.is_file():assert path.read_bytes()==(pair/TREE/path.relative_to(core/TREE)).read_bytes()
    for folder in (pair,pair/'cross'):passed(folder,'dq337','pin capture')
    pins=(pair/'dq337-pins.txt').read_bytes()
    assert len(pins.splitlines())==77151 and pins==(pair/'cross/dq337-pins.txt').read_bytes()
    paired=picture(arm,pair,'dq337',OUT/'paired')
    assert paired==picture(arm,pair/'cross','dq337',OUT/'paired')
    report['same_run_dq3']=dict(pin_samples=len(pins.splitlines()),legacy_equal=True,picture=paired)
    report['streams']={}
    for game in GAMES:
        trace=json.loads((OUT/'streams'/game/'report.json').read_bytes())
        message=passed(core,'stream-'+game,'MMC5 stream')
        assert message==passed(cross,'stream-'+game,'MMC5 stream')
        assert message==f"PASS MMC5 stream frames=7212 writes={trace['writes']} windows={trace['windows']}"
        assert trace['frames']==7212 and trace['windows']==4*7212
        report['streams'][game]=dict(**trace,reset=passed(core,'cold-'+game,'reset vector and 256 ROM reads'))

        acknowledgements={}
        for mode in ('debug','release'):
            for profile in ('unified','legacy'):
                key=mode+'-'+profile
                lines=(core/'cpu'/game/key/'events').read_text().splitlines()
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [generation for clock,line,generation in final]==[1,2,3]
                acknowledgements[key]=[line for clock,line,generation in final]
                if profile=='unified':
                    reference=final
                if profile=='legacy':
                    assert reference==final
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        report['streams'][game].update(final_ack_lines=acknowledgements,
              cpu=json.loads((core/(game+'-cpu.json')).read_bytes()))
    report['scope']=('Mesen end-of-frame PRG samples after ordered $5100..$5117 writes. '
                     'Boot boundary test skips middle writes. Two gameplay snapshots and one paired DQ3 capture. The linked ARM sends three '
                     'generations on two scenes to the 65816 programs with modelled SPI and fixture tiles. '
                     'NMI seeds are partial Mesen state conversions. Legacy pixel equality and ARM reconstruction are checked separately from reference differences. Separate save, menu and FAT tests. No hardware FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1337.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    with ZipFile(PRIOR/'handoff'/prior['archives']['debug']['zip']) as z:
        dbg={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage'].update(debug_retired_bytes=dbg,debug_saved_bytes=sum(dbg.values())-report['fit']['image_bytes'])
    baseline1310=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=46)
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
            assert entry['image_bytes']==size
            assert entry['saved_bytes']==report['storage']['debug_saved_bytes' if mode=='debug' else 'saved_bytes']
            report['storage']['by_mode'][mode]=dict(board_bytes=size,saved_vs_1310=baseline1310[mode]['image_bytes']-size)
            with ZipFile(PRIOR/'handoff'/prior['archives'][mode]['zip']) as old_zip:
                base=json.loads(old_zip.read('manifest.json'))['files']
                assert all(hashes[k]==base[k] for k in target-{NAME})
            assert hashes[NAME]==report['fit']['image_sha256']
            assert all(sha(z.read('sd2snes/'+k))==v for k,v in hashes.items())
            installed[mode]=set(hashes)
            assert manifest['edition']==1338 and manifest['profile']==mode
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
    assert report['edition']==1338 and prior['edition']==1337
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
