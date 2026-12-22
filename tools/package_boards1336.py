# SPDX-License-Identifier: MIT
"""Verify the merged MMC1 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1336 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1336 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR
from play_boards1336 import CARTS,GAMES,rom,CAP,SCENES,SAVE


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1335.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1336,baseline=1335,arm_trial=arm.name,core_trial=core.name,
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
    import struct
    data=(CAP/'following'/(key+'.trace')).read_bytes().split(b'\n',1)[1][4384:]
    for _ in range(2):data=data[4+struct.unpack_from('<I',data)[0]:]
    pattern=data[4:4+struct.unpack_from('<I',data)[0]]
    assert len(pattern)==struct.unpack_from('<I',data)[0]==1<<CARTS[chip[0]][2]
    result=render(root,key,1336,arm,CARTS,chip,pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    assert result['status'] =='match'
    assert result['reference_diff']==0
    for mode,plan in result['plans'].items():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    report['saves']=json.loads((arm/'slot-checks.json').read_bytes())
    report['legacy_surom']=json.loads((arm/'separate.json').read_bytes())
    report['references']={}
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins),
        scope='Sampled paths. Static mode feeds RAM_ADDR[13:14]. External I/O is not fully constrained.')
    import csv
    with (core/'fit/sram.tsv').open() as f:
        samples=list(csv.DictReader(f,delimiter='\t'))
    delays={}
    for port in ('RAM_ADDR','RAM_WE','RAM_DATA','RAM_OE'):
        times=[float(r['data_delay_ns']) for r in samples if r['group']=='output' and r['to'].startswith(port)]
        delays[port]=[min(times),max(times)]
    report['output_probe']['sram_output_delay_min_max_ns']=delays
    for suffix,original,ref in [('sx',SMALL,OUT/'ref-sx'),('sx16',LARGE,OUT/'ref-sx16')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        # The 16 KiB board already uses RAM_ADDR[15] to select a snapshot
        # region separate from the four battery banks.
        for new,prev in zip(ports(core/'fit'),ports(ref),strict=True):
            assert (new-prev)<=({'RAM_ADDR[15]'} if suffix=='sx' else set())
        delta=final_pins-endpoints(ref)
        if suffix=='sx16':
            # Check the bound mode's two extra paths separately. The mode
            # is selected before the CPU starts and cannot rebind mid-run.
            for signal,counts in old.items():
                limit=2 if signal=='Unconstrained Output Port Paths' else 0
                assert all(a<=b+limit for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
            assert {s.split()[-1] for s in delta if '|sx_small' in s}=={'RAM_ADDR[13]','RAM_ADDR[14]'}
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    new_sampled_pairs=len(delta),unconstrained_setup_hold=old)
    assert (core/TREE/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    report['rtl_trial']=core.name
    report['modes']={}
    # Only reuse component results when their complete compiled sources
    # and, for the SPI test, the in-game payload match byte for byte.
    units=core if (core/'scrub-vsim.log').exists() else OUT/'trial02'
    for unit in ('cart_nrom','nes_checkpoint_memory','nes_local_memory','nes_native_ciram165',
                 'nes_rom_loader','nes_rom_physical','nes_rom_boot','nes_rom_spi',
                 'nes_checkpoint_spi','nes_run_observer134'):
        f=unit+'.sv'
        assert (core/TREE/f).read_bytes()==(units/TREE/f).read_bytes()
    report['unit_trial']=units.name
    report['scrub']=passed(units,'scrub','warm scrub 16384 bytes')
    report['read16']={}
    for group in ('bank','fetch'):
        phases=[]
        for phase in (1,2):
            text=(core/f'{group}-1-vsim{phase}.log').read_text(errors='replace')
            assert '# Errors: 0,' in text and '# PASS deadline replay' in text
            phases.append(phase)
        report['read16'][group]=phases
    for name,(_,p,c,_) in CARTS.items():
        token=f'{TREE} {1<<p:08x}'
        report['modes'][name]=dict(loader=passed(units,'loader-'+name,token),
                                    registers=passed(units,'registers-'+name,'MMC1 '))
        assert '131072' in report['modes'][name]['registers']
        words=5730 if c==13 else 6754
        report['modes'][name]['limit']=passed(units,'limit-'+name,f'rejected first out-of-range word {words}')
    cross=OUT/'cross'
    report['cases']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,core,key))
        passed(cross,key,'pin capture')
        pins=(core/(key+'-pins.txt')).read_bytes()
        other=(cross/(key+'-pins.txt')).read_bytes()
        if GAMES[game][0]=='sx16':
            # SX16 lacks the nine new upper bits for address writes and
            # pattern data. Compare every common bit, including the upper
            # two scanline bits sharing a hex digit with the new pins.
            def common(data):
                for line in data.splitlines():
                    gap,value,y,x,c=line.split()
                    yield gap,int(value[-82:-81],16)&3,value[-81:],y,x,c
            assert all(a==b for a,b in zip(common(pins),common(other),strict=True))
        else:assert pins==other
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        assert info['pin_samples']==77151
        before=picture(arm,cross,key)
        assert before['pin_sha256']==sha(other) and info['picture']['pin_sha256']==sha(pins)
        assert before==dict(info['picture'],pin_sha256=sha(other))
        info['legacy_pin_sha256']=sha(other)
        info['common_pins_identical']=True
        if game in SAVE and key==game+str(SAVE[game]):
            data=(core/(key+'-gameplay.bin')).read_bytes()
            assert data==(units/(key+'-gameplay.bin')).read_bytes()
            assert sha(data)==report['saves'][game]['gameplay_payload']
            info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                        spi=passed(units,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
        else:
            info['capture']=passed(core,key,'pin capture')
    report['streams']={}
    for game,trace in json.loads((OUT/'streams/report.json').read_bytes()).items():
        message=passed(units,'stream-'+game,'MMC1 stream')
        assert message==passed(cross,'stream-'+game,'MMC1 stream')
        assert message==f"PASS MMC1 stream frames=7212 writes={trace['writes']}"
        assert trace['frames']==7212
        report['streams'][game]=dict(**trace,mapped_windows_checked=7212*12,
            reset=passed(core,game,'reset vector and 256 ROM reads'))
    assert set(report['streams'])==set(GAMES)
    for game in SAVE:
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
                    assert [l for _,l,_ in reference]==acknowledgements[key]
                    assert all(abs(x[0]-y[0])<1364 for x,y in zip(reference,final,strict=True))
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        report['streams'][game].update(final_ack_lines=acknowledgements,
              cpu=json.loads((core/(game+'-cpu.json')).read_bytes()))
    report['scope']=('Mesen frame-end bank samples and ordered CPU writes, with an idle cycle between writes. '
                     'PRG sampled with PPU A12 low. Separate tests cover both A12 levels. '
                     'Two gameplay snapshots and one title transition. The linked ARM sends three '
                     'generations on two scenes to the 65816 programs with modelled SPI and fixture tiles. '
                     'Separate RAM, image, save, menu and FAT tests. No hardware FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1335.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=48)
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
            with ZipFile(PRIOR/'handoff'/prior['archives'][mode]['zip']) as old_zip:
                base=json.loads(old_zip.read('manifest.json'))['files']
                assert all(hashes[k]==base[k] for k in target-{NAME})
            assert hashes[NAME]==report['fit']['image_sha256']
            assert all(sha(z.read('sd2snes/'+k))==v for k,v in hashes.items())
            installed[mode]=set(hashes)
            assert manifest['edition']==1336 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    assert installed['debug']==installed['release']
    differences=sorted(k for k in target if profiles['debug'][k]!=profiles['release'][k])
    assert differences==['nes-chrram.bi3','nes-m5.bi3']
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
    assert report['edition']==1336 and prior['edition']==1335
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
