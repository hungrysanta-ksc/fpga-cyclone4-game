# SPDX-License-Identifier: MIT
"""Verify the merged mapper 165 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1339 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1339 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR,BASE
from play_boards1339 import CARTS,GAMES,rom,CAP,SCENES,FRAMES
from test_boards1339 import scene


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1338.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1339,baseline=1338,arm_trial=arm.name,core_trial=core.name,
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
    chip=GAMES[game]
    pattern=rom(game).read_bytes()[16+(1<<CARTS[chip[0]][1]):]
    assert len(pattern)==1<<CARTS[chip[0]][2]
    # Same 4 KiB state payload, distinct physical aperture in legacy m165.
    legacy_small=root.name=='cross' and chip[0]=='m165'
    pattern=bytearray(pattern.ljust(262144,b'\0'))
    ram=32 if legacy_small else 59
    pattern[ram*4096:(ram+1)*4096]=scene(key)[784:4880]
    for lo in (range(33) if legacy_small else range(16,32)):
        for hi in range(ram+1):
            offset=((0x3000 if legacy_small else 0x3800)+(lo<<6)+hi)*16
            pattern[offset:offset+8]=pattern[4096*lo+0xfd0:4096*lo+0xfd8]
            pattern[offset+8:offset+16]=pattern[4096*hi+0xfd8:4096*hi+0xfe0]
    result=render(root,key,1339,arm,CARTS,chip,pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    # Keep Mesen deviations visible. Only approve an identical legacy
    # trace, including the pixel coordinates, beam times and CHR bus.
    assert result['status']=='match'
    assert result['plans']['debug']==result['plans']['release']
    for mode,plan in result['plans'].items():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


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
        scope='Sampled register to pin paths. External I/O is not fully constrained.')
    for suffix,original,ref in [('m165x',LARGE,OUT/'ref-m165x'),('m165',SMALL,OUT/'ref-m165')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        assert ports(core/'fit')==ports(ref)
        assert report['unconstrained_setup_hold']==old
        delta=final_pins-endpoints(ref)
        # Fitter sampling changes the command bus bit for two existing
        # outputs. No new mode-dependent endpoint is expected here.
        assert (original/'nes_plan_spi200.sv').read_bytes()==(core/TREE/'nes_plan_spi200.sv').read_bytes()
        removed=endpoints(ref)-final_pins
        if suffix=='m165':
            assert {r.replace('|command[0]','|command[1]') for r in removed}==delta
            assert len(delta)==4 and {r.split()[-1] for r in delta}=={'SPI_MISO','SNES_DATA[7]'}
        else:assert not removed and not delta
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    new_sampled_pairs=len(delta),additional_samples=sorted(delta),
                    replaced_samples=sorted(removed),unconstrained_setup_hold=old)
    assert (core/TREE/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    report['rtl_trial']=core.name
    report['modes']={}
    for name in CARTS:
        report['modes'][name]=dict(loader=passed(core,'boot-'+name,'1339 debug and fast boot'),
                                   registers=passed(core,'registers-'+name,'mapper165 pins'),
                                   pending=passed(core,'pending-'+name,'mapper165 outstanding'))
    report['planes']=passed(core,'planes','1020 plane')
    cross=OUT/'cross'
    report['cases']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,core,key))
        passed(cross,key,'pin capture')
        pins=(core/(key+'-pins.txt')).read_bytes()
        other=(cross/(key+'-pins.txt')).read_bytes()
        # The bottom 237 bits are scroll, pattern, mask, palette and access.
        # Only translate RAM page $220 in the 22-bit address immediately above.
        if game=='v43':
            count=0
            assert len(other.splitlines())==77151
            for a,b in zip(pins.splitlines(),other.splitlines()):
                if a==b:continue
                x,y=a.split(),b.split()
                assert x[:1]+x[2:]==y[:1]+y[2:]
                live,old=int(x[1],16),int(y[1],16)
                assert (old>>249)&1023==0x220 and live==old^(0x1b<<249)
                count+=1
            info['ram_relocations']=count
        else:assert pins==other
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        assert info['pin_samples']==77151
        before=picture(BASE,cross,key)
        assert before['pin_sha256']==sha(other) and info['picture']['pin_sha256']==sha(pins)
        assert before==dict(info['picture'],pin_sha256=sha(other))
        info['legacy_pin_sha256']=sha(other)
        info['common_pins_identical']=True
        info['legacy_reference_diff']=before['reference_diff']
        info['new_pixel_differences_vs_original']=0
        assert frame==FRAMES[key]
        data=(core/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    admission=passed(core,'admit-'+key,'1339 live capture'),
                    spi=passed(core,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
    report['streams']={}
    for game in GAMES:
        trace=json.loads((OUT/'streams'/game/'report.json').read_bytes())
        bus=json.loads((OUT/'streams'/game/'usage.json').read_bytes())
        trace['post_increment_only']={str(f):bus[str(f)] for f in trace['retained_increment_frames']}
        assert all(u['mask']&24==0 for u in trace['post_increment_only'].values())
        message=passed(core,'stream-'+game,'SH2 stream')
        assert message==passed(cross,'stream-'+game,'SH2 stream')
        assert message==f"PASS SH2 stream frames=7212 writes={trace['writes']} triggers={trace['retained']} windows=14424"
        assert trace['frames']==7212 and trace['windows']==2*7212
        report['streams'][game]=dict(**trace,reset=passed(core,'cold-'+game,'reset vector and 256 ROM reads'))

        acknowledgements={}
        for mode in ('debug','release'):
            for profile in ('unified','legacy'):
                key=mode+'-'+profile
                lines=(core/'cpu'/game/key/'events').read_text().splitlines()
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [generation for clock,line,generation in final]==[1,2,3]
                assert all(225<=line<=246 for clock,line,generation in final)
                acknowledgements[key]=[line for clock,line,generation in final]
                if profile=='unified':
                    reference=final
                if profile=='legacy':
                    assert reference==final
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        report['streams'][game].update(final_ack_lines=acknowledgements,
              cpu=json.loads((core/(game+'-cpu.json')).read_bytes()))
    report['scope']=('Mesen frame-end CHR windows after all mapper writes and the last latch triggers per pattern table. '
                     'Boot tests skip middle writes. Three NMI snapshots. Linked ARM sends three '
                     'generations on three scenes to the 65816 programs with modelled SPI and fixture tiles. '
                     'NMI seeds are partial Mesen state conversions. Legacy pixel equality and ARM reconstruction are checked separately from reference differences. Separate save, menu and FAT tests. No hardware FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1338.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    baseline=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=45)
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
            assert manifest['edition']==1339 and manifest['profile']==mode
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
    assert report['edition']==1339 and prior['edition']==1338
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
