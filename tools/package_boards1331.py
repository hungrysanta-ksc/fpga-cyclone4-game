# SPDX-License-Identifier: MIT
"""Verify the shared MMC3 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1331 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1331 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR
from play_boards1331 import CARTS,GAMES,rom,CAP


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1330.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1331,baseline=1330,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,
                headers=json.loads((arm/'headers.json').read_bytes()))
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def picture(arm,root,key,start=False):
    target=root/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    cap=CAP/'start' if start else CAP/'extra' if root.name=='extra' else CAP
    shutil.copyfile(cap/'following'/target.name,target)
    chip=GAMES[key]
    pattern=rom(key).read_bytes()[16+(1<<CARTS[chip[0]][1]):]
    result=render(root,key,1331,arm,CARTS,chip,pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    if result['status']=='capture_rejected':
        if start:
            assert key=='sol' and 'patcherr=08' in result['capture'] and 'groups=0' in result['capture']
            control=root.parent/('control-start-'+key)
        else:
            assert root.name!='extra' and key=='cup'
            assert 'errors=0002000' in result['capture'] and 'objects=128' in result['capture']
            control=root/'control-cup'
        passed(control,key,'pin capture')
        assert (control/(key+'-pins.txt')).read_bytes()==(root/(key+'-pins.txt')).read_bytes()
        old=(control/f'replay-1331-{key}-vsim.log').read_text()
        assert result['capture'] in old and '# Errors: 0,' in old
        result['legacy_pins_identical']=True
        return result
    assert result['reference_pixels']==57344
    if result['reference_diff']:
        control=(root.parent if start else root)/('control-'+('start-' if start else '')+key)
        passed(control,key,'pin capture')
        assert (control/(key+'-pins.txt')).read_bytes()==(root/(key+'-pins.txt')).read_bytes()
        result['legacy_pins_identical']=True
    assert result['status'] in ('match','reference_diff')
    for mode,plan in result['plans'].items():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    scenes=core
    for ref in (SMALL,LARGE):
        assert (core/TREE/'sink-program.hex').read_bytes()==(ref/'sink-program.hex').read_bytes()
    report['gameplay_trial']=scenes.name
    report['addresses']=passed(core,'addresses','393216')
    report['additional']={}
    for key in ('cup','sol'):
        target=core/'extra'
        frame=int((CAP/'extra'/(key+'.trace')).read_bytes().split(b' ',1)[0])
        report['additional'][key]=dict(frame=frame,picture=picture(arm,target,key))
    report['boundary']=passed(core,'boundary','dual-clock geometry 18 starts 18 retained resumes 18 revoked restarts')
    report['saves']=json.loads((arm/'slot-checks.json').read_bytes())
    report['streams']=json.loads((OUT/'streams/report.json').read_bytes())
    for game in GAMES:
        stream=report['streams'][game]
        assert stream['frames']==7212
        stream['rtl']=passed(core,'stream-'+game,f"MMC3 stream frames=7212 writes={stream['writes']}")
        stream['original']=passed(core,'old-stream-'+game,f"MMC3 stream frames=7212 writes={stream['writes']}")
    report['references']={}
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins))
    for suffix,original,ref in [('tf',LARGE,OUT/'ref-tf'),('m4tv',SMALL,OUT/'ref-m4tv')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        for signal,counts in paths(ref).items():
            assert all(a<=b for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
        for new,old in zip(ports(core/'fit'),ports(ref),strict=True):assert not new-old
        # ROM_ADDR[14] carries byte bit 16 for the large profile only.
        # This register-to-pin pair must already exist in the large reference.
        extra=final_pins-endpoints(ref)
        if suffix=='tf':assert not extra
        else:
            assert extra=={f'{check}\tnes_live_joint:core|nes_spi_boot:loader_boot|nes_rom_boot:boot|nes_rom_loader:loader|load_address[14]\tROM_ADDR[14]' for check in ('setup','hold')}
            report['output_probe']['large_only']=sorted(extra)
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                                          unconstrained_setup_hold=paths(ref),no_new_unconstrained_ports=True)
    report['modes']={}
    for name,(_,p,c,_) in CARTS.items():
        token=f'{TREE} {(1<<p)+(1<<c):08x}'
        report['modes'][name]=dict(loader=passed(scenes,'loader-'+name,token),
                                  registers=passed(scenes,'registers-'+name,'MMC3 PRG mask'))
    report['cases']={}
    cold=core/'cold' if (core/'cold').exists() else OUT/'trial01/cold'
    for path in (cold/TREE).rglob('*'):
        if path.is_file() and path.name not in ('nes_rom_loader.sv','nes_plan_spi200.sv'):
            assert path.read_bytes()==(core/TREE/path.relative_to(cold/TREE)).read_bytes()
    report['reset_trial']=cold.parent.name+'/cold, same NES and collector sources as trial02. No SPI loader or plan endpoint in reset fixture.'
    for key in GAMES:
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        data=(scenes/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][key]['payload_sha256']
        report['cases'][key]=dict(frame=frame,picture=picture(arm,scenes,key),
            reset=passed(cold,key,'pin capture PRG='),
            first_disabled=passed(cold,'replay-1331-'+key,'replay normal=0 blank=0 raw=0 clip=0 valid=0'),
            first_active_nmi=int((CAP/'start'/(key+'.trace')).read_bytes().split(b' ',1)[0]),
            active=picture(arm,core/'start',key,True),
            save=passed(scenes,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
            spi=passed(scenes,key+'-checkpoint','cart SPI 2658 words each way'))
    report['scope']='7212 Mesen frames per game. Compared 4 PRG and 8 CHR mappings per frame after ordered writes on both boards. First disabled PPU raster, active NMI and gameplay checkpoints tested separately. SystemVerilog restore, SPI, linked ARM and 65816 menu tested separately. No physical FPS measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1330.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=53)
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
            assert manifest['edition']==1331 and manifest['profile']==mode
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
    (REPO/'analysis/nes-boards1331.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in GAMES:
            picture(arm,core,action)
        elif action.startswith('extra-'):
            picture(arm,core/'extra',action[6:])
        elif action.startswith('start-'):
            picture(arm,core/'start',action[6:],True)
        else:
            {'setup':setup,'package':package}[action](arm,core)
