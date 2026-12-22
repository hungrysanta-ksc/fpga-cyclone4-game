# SPDX-License-Identifier: MIT
"""Verify the merged MMC3 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1347 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render,compare_picture
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1347 import TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR,BASE
from play_boards1347 import CARTS,GAMES,rom,SCENES,CAP
from plan_cart1106 import fields


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1345.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=False)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1347,baseline=1345,arm_trial=arm.name,core_trial=core.name,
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
    game=key
    shutil.copyfile(CAP/'following'/target.name,target)
    p=CARTS[GAMES[game][0]][1]
    pattern=rom(game).read_bytes()[16+(1<<p):]
    legacy=root/'legacy'/GAMES[game][0]
    (legacy/'following').mkdir(exist_ok=True)
    shutil.copyfile(target,legacy/'following'/target.name)
    previous=render(legacy,key,1347,BASE,CARTS,GAMES[game],pattern)
    result=render(root,key,1347,arm,CARTS,GAMES[game],pattern)
    assert result['status'] in ('match','reference_diff') and result==previous
    n,diff=compare_picture(root,key)
    assert compare_picture(legacy,key)==(n,diff)
    assert all(plan['reconstructed_pixels']==57344 and plan['reconstructed_mismatches']==0
               for plan in result['plans'].values())
    result['same_as_1345']=True
    result['new_reference_differences']=0
    print(key,result['status'],result['reference_diff'],flush=True)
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
        scope='Register to pin paths. External I/O is not fully constrained.')
    for name,original in [('m4-32',SMALL),('chrrom',LARGE)]:
        ref=OUT/('ref-'+name)
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        extra=final_pins-endpoints(ref)
        if name=='m4-32':
            assert ports(core/'fit')==ports(ref)
            assert report['unconstrained_setup_hold']==old
        else:
            assert all(x-y in (set(),{'ROM_ADDR[17]'}) and not y-x
                       for x,y in zip(ports(core/'fit'),ports(ref),strict=True))
        report['references'][name]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    additional_samples=sorted(extra),removed_samples=sorted(endpoints(ref)-final_pins),
                    unconstrained_setup_hold=old)
        assert (core/TREE/'sink-program.hex').read_bytes()==(original/'sink-program.hex').read_bytes()
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            assert f.read_bytes()==(core/'fit'/'inputs'/f.relative_to(core/TREE)).read_bytes()
    assert not final_pins-(endpoints(OUT/'ref-chrrom') | endpoints(OUT/'ref-m4-32'))
    report['geometry_vectors']=json.loads((arm/'geometry.json').read_bytes())
    assert report['geometry_vectors']==dict(debug=353,release=353)
    report['full_load']={name:passed(core,'full-load-'+name,str((1<<p)+(1<<c))+' writes')
                         for name,(_,p,c,_) in CARTS.items()}
    report['modes']={name:passed(core,'boot-'+name,'1347 debug and fast boot') for name in CARTS}
    report['registers']={name:passed(core,'registers-'+name,'MMC3 PRG mask, 512 CHR bank/preview pairs') for name in CARTS}
    report['addresses']=passed(core,'addresses','1179648 loader and independent readback offsets')
    report['boundary']=passed(core,'boundary','dual-clock geometry 18 starts 18 retained resumes 18 revoked restarts')
    report['streams']=json.loads((OUT/'streams/report.json').read_bytes())
    for key in GAMES:
        line=f"MMC3 stream frames=7212 writes={report['streams'][key]['writes']}"
        for prefix in ('stream-','old-stream-'):passed(core,prefix+key,line)
    report['cases']={}
    for key,game in SCENES.items():
        legacy=core/'legacy'/GAMES[game][0]
        info=report['cases'][key]=dict(input_sha256=sha((CAP/(key+'.trace')).read_bytes()),
                                       frame=int((CAP/(key+'.trace')).read_bytes().split()[0]))
        pins=(core/(key+'-pins.txt')).read_bytes()
        assert pins==(legacy/(key+'-pins.txt')).read_bytes()
        assert fields(key,OUT=core,edition=1347)==fields(key,OUT=legacy,edition=1347)
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        data=(core/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    reference=passed(legacy,key,'pin capture'),
                    spi=passed(core,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'),
                    reset=passed(core,'cold-'+key,'reset vector and 256 ROM reads'))
        ack={}
        for mode in ('debug','release'):
            for profile in ('unified','legacy'):
                label=mode+'-'+profile
                lines=(core/'cpu'/game/label/'events').read_text().splitlines()
                final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
                assert [generation for clock,line,generation in final]==[1,2,3]
                assert all(225<=line<=261 for clock,line,generation in final)
                ack[label]=final
            assert ack[mode+'-unified']==ack[mode+'-legacy']
        info.update(final_ack=ack,cpu=json.loads((core/(game+'-cpu.json')).read_bytes()))
    report['pictures']={k:picture(arm,core,k) for k in GAMES}
    assert all(r['same_as_1345'] for r in report['pictures'].values())
    report['scope']=('Four post-start snapshots, partial Mesen NMI conversions without database overrides. '
                     'Legacy pin reference and combined RTL game/STOP/restore, SPI and capture. All byte write strobes, '
                     'separate debug boundary readbacks. Three generations on each linked ARM and embedded '
                     '65816 program with SPI model and fixture tiles. Separate menu/FAT tests. No physical FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1345.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    baseline=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=39)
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
            assert manifest['edition']==1347 and manifest['profile']==mode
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
    assert report['edition']==1347 and prior['edition']==1345
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in GAMES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
