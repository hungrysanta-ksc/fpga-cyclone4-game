# SPDX-License-Identifier: MIT
"""Verify the merged FME-7 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1333 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1333 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR,program
from play_boards1333 import CARTS,GAMES,rom,CAP,SCENES,SAVE


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1332.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(SMALL/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1333,baseline=1332,arm_trial=arm.name,core_trial=core.name,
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
    result=render(root,key,1333,arm,CARTS,chip,rom(game).read_bytes()[16+(1<<CARTS[chip[0]][1]):])
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    assert result['status'] in ('match','reference_diff')
    assert result['reference_diff']==(24 if key=='danpei2700' else 0)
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
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins))
    for suffix,original,ref in [('fm1',SMALL,OUT/'ref-fm1'),('fme',LARGE,OUT/'ref-fme')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        for signal,counts in paths(ref).items():
            assert all(a<=b for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
        for new,old in zip(ports(core/'fit'),ports(ref),strict=True):assert not new-old
        # Physical ROM_ADDR[15] is byte address bit 17. It is constant
        # for the short cartridge. Only FME's upper CHR half drives it.
        delta=final_pins-endpoints(ref)
        if suffix=='fm1':
            path='nes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|load_address[15]\tROM_ADDR[15]'
            assert delta=={check+'\t'+path for check in ('setup','hold')}
            assert delta<=endpoints(OUT/'ref-fme')
            loader=(core/TREE/'nes_rom_loader.sv').read_text()
            assert "{4'h8,loaded_bytes[18],loaded_bytes[16:0]}" in loader
            assert "load_address<={2'd0,byte_address[21:4]," in loader
            for i in range(0x60000):
                address=i if i<0x20000 else 0x200000+(i-0x20000)
                assert (address>>17)&1==int(i>=0x40000)
        else:
            assert not delta
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                                          additional_output_pairs=sorted(delta),
                                          unconstrained_setup_hold=paths(ref),no_new_unconstrained_ports=True)
    fitted=core
    assert bytes.fromhex((fitted/TREE/'sink-program.hex').read_text())==program()
    report['window_pixels']=json.loads((fitted/'clip.json').read_bytes())
    assert len(report['window_pixels'])==4
    # Only the embedded 65816 changes. Use the RTL tests on the same
    # sources, with the new program exercised separately in Mesen.
    core=OUT/'trial01'
    def sources(folder):
        return {f.relative_to(folder):sha(f.read_bytes()) for f in folder.rglob('*')
                if f.is_file() and f.name!='sink-program.hex'}
    assert sources(fitted/TREE)==sources(core/TREE)
    report['rtl_trial']=core.name
    report['modes']={}
    for name,(_,p,c,_) in CARTS.items():
        token=f'{TREE} {(1<<p)+(1<<c):08x}'
        report['modes'][name]=dict(loader=passed(core,'loader-'+name,token),
                                    registers=passed(core,'registers-'+name,'FME-7 banks'))
        assert 'underflow' in report['modes'][name]['registers']
    cross=OUT/'cross'
    assert (core/TREE/'sink-program.hex').read_bytes()==(SMALL/'sink-program.hex').read_bytes()
    for name,other in [('fm1',LARGE),('fme',SMALL)]:
        assert (cross/name/'sink-program.hex').read_bytes()==(other/'sink-program.hex').read_bytes()
        report['modes'][name]['cross_menu']={k:next(line for line in (cross/f'{name}-menu-{k}.log').read_text(errors='replace').splitlines() if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    report['cases']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,core,key))
        passed(cross,key,'pin capture')
        assert (cross/(key+'-pins.txt')).read_bytes()==(core/(key+'-pins.txt')).read_bytes()
        assert picture(arm,cross,key)==info['picture']
        info['legacy_pins_identical']=True
        if key==game+str(SAVE[game]):
            data=(core/(key+'-gameplay.bin')).read_bytes()
            assert sha(data)==report['saves'][game]['gameplay_payload']
            info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                        spi=passed(core,key+'-checkpoint','cart SPI 2658 words each way'))
        else:
            info['capture']=passed(core,key,'pin capture')
    report['streams']={}
    for game in GAMES:
        expected=json.loads((OUT/'streams/report.json').read_bytes())[game]
        log=passed(core,'stream-'+game,'FME7 stream')
        row={k:int(v) for k,v in (s.split('=') for s in log.split()[3:])}
        assert row['frames']==7212 and row['writes']==expected['writes']
        row['mapped_windows_checked']=7212*12-30
        row['prg_banks']=len(expected['prg8'])
        row['chr_banks']=len(expected['chr1'])
        assert log==passed(cross,'stream-'+game,'FME7 stream')
        acknowledgements={}
        for mode in ('debug','release'):
            for profile in ('unified','small','large'):
                key=mode+'-'+profile
                lines=(cross/'cpu'/game/key/'events').read_text().splitlines()
                if game=='bat' and profile=='large':
                    assert 'rejected packet 43 op 3 status e0' in lines[-1]
                    report['modes']['fme']['legacy_batman_clip_rejected']=True
                    continue
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [generation for clock,line,generation in final]==[1,2,3]
                acknowledgements[key]=[line for clock,line,generation in final]
                if profile=='unified':
                    reference=final
                if profile==('small' if game=='bat' else 'large'):
                    assert [l for _,l,_ in reference]==acknowledgements[key]
                    assert all(abs(x[0]-y[0])<1364 for x,y in zip(reference,final,strict=True))
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        # The very first raster is forced blank. Compare pins and require
        # both collectors to withhold it. Verify visible scenes above.
        assert (cross/(game+'-pins.txt')).read_bytes()==(core/(game+'-pins.txt')).read_bytes()
        raster=passed(core,'replay-1333-'+game,'replay')
        assert raster==passed(cross,'replay-1333-'+game,'replay') and 'valid=0' in raster
        report['streams'][game]=dict(**row,reset=passed(core,game,'pin capture PRG='),
              final_ack_lines=acknowledgements,
              first_raster=raster,cold_pins_identical=True,first_raster_published=False,
              cpu=json.loads((cross/(game+'-cpu.json')).read_bytes()))
    report['scope']='7212 Mesen frames per title, 12 windows per frame excluding 30 unassigned startup entries per title. Fixed and switchable wiring compared on identical NES pins. Linked ARM sends three generations per game to the selected 65816 program with modelled SPI and fixture tile payloads. The older Danpei program rejects Batman at SEAL. Independent render, save, menu and FAT tests. No hardware FPS claim.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1332.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=51)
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
            assert manifest['edition']==1333 and manifest['profile']==mode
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
    assert report['edition']==1333 and prior['edition']==1332
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action=='pictures':
            for key in SCENES:picture(arm,core,key)
        else:
            {'setup':setup,'package':package}[action](arm,core)
