# SPDX-License-Identifier: MIT
"""Verify the merged AxROM/UxROM image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1344 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1344 import TREE,AU,AXU,NAME,REPO,OUT,PRIOR,BASE
from play_boards1344 import CARTS,GAMES,rom,SCENES,chip,family,au
from plan_cart1106 import fields


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1343.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(AXU/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1344,baseline=1343,arm_trial=arm.name,core_trial=core.name,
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
    CAP=family(SCENES[key]).CAP
    shutil.copyfile(CAP/'following'/target.name,target)
    game=SCENES[key]
    data=(root/(key+'-gameplay.bin')).read_bytes()
    name,crc=GAMES[game]
    assert len(data)==21264
    pattern=data[784:8976]
    from test_cart1102 import seed
    assert pattern==seed(key,OUT=CAP/'following')[784:8976]
    result=render(root,key,1344,arm,{name:chip(game)},(name,crc),pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    assert result['reference_pixels']==57344
    from package_cart1113 import compare_picture
    other=family(game).OUT/'trial01'
    previous=1328 if game in au.GAMES else 1340
    prior=json.loads((REPO/f'analysis/nes-boards{previous}.json').read_bytes())['cases'][key]
    assert (result['status'],result['reference_diff'])==(prior['picture']['status'],prior['picture']['reference_diff'])
    assert result['status'] in ('match','reference_diff')
    assert data==(other/(key+'-gameplay.bin')).read_bytes()
    assert target.read_bytes()==(other/'following'/target.name).read_bytes()
    rows=(root/(key+'-pins.txt')).read_bytes().splitlines()
    ref=(other/(key+'-pins.txt')).read_bytes().splitlines()
    passed(other,key,'SAVE STOP cold LOAD')
    assert len(rows)==len(ref)==77151
    assert all(a.split()==b.split() for a,b in zip(rows,ref))
    assert compare_picture(root,key)==compare_picture(other,key)
    assert fields(key,OUT=root,edition=1344)==fields(key,OUT=other,edition=previous)
    result['legacy_raster_identical']=True
    result['legacy_payload_identical']=True
    assert result['plans']['debug']==result['plans']['release']
    for plan in result['plans'].values():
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
        scope='Register to pin paths. External I/O is not fully constrained.')
    for suffix,original,edition in [('au',AU,1328),('axu',AXU,1340)]:
        ref=original.parent
        rbf=(ref/'board.rbf').read_bytes()
        assert sha(rbf)==json.loads((REPO/f'analysis/nes-boards{edition}.json').read_bytes())['fit']['rbf_sha256']
        old=paths(ref)
        assert ports(core/'fit')==ports(ref)
        extra=final_pins-endpoints(ref)
        assert report['unconstrained_setup_hold']==old
        assert not endpoints(ref)-final_pins and not extra
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    additional_samples=sorted(extra),unconstrained_setup_hold=old)
    assert (core/TREE/'sink-program.hex').read_bytes()==(AXU/'sink-program.hex').read_bytes()
    play=core
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            assert f.read_bytes()==(core/'fit'/'inputs'/f.relative_to(core/TREE)).read_bytes()
    report['geometry_vectors']=json.loads((arm/'geometry.json').read_bytes())
    assert report['geometry_vectors']==dict(debug=353,release=353)
    report['left_edge']=json.loads((core/'left.json').read_bytes())
    assert len(report['left_edge'])==4
    report['full_load']=passed(core,'full-load','524288 writes')
    report['masks']=[passed(core,'replay-1344-mask'+str(i),'replay') for i in range(5)]
    report['selector']=passed(core,'selector','256 SPI commands')
    report['modes']={name:passed(core,'boot-'+name,'1344 debug and fast boot') for name in CARTS}
    report['boundary']=passed(core,'boundary','dual-clock geometry 88')
    report['registers']=passed(core,'registers','22 modes 5632')
    report['epoch']=passed(core,'epoch','serial exhaustion')
    report['cases']={}
    report['streams']={}
    for key,game in SCENES.items():
        frame=int((family(game).CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        info=report['cases'][key]=dict(frame=frame,picture=picture(arm,play,key))
        pins=(play/(key+'-pins.txt')).read_bytes()
        info.update(pin_samples=len(pins.splitlines()),pin_sha256=sha(pins))
        assert info['pin_samples']==77151 and info['picture']['pin_sha256']==sha(pins)
        assert frame>0
        data=(play/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(play,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    spi=passed(play,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
        trace=json.loads((family(game).OUT/'streams/report.json').read_bytes())[game]
        message=passed(core,'stream-'+game,'latch stream')
        assert message==f"PASS latch stream frames=7212 writes={trace['writes']}"
        report['streams'][game]=dict(**trace,reset=passed(play,'cold-'+key,'reset vector and 256 ROM reads'))

        acknowledgements={}
        deltas={}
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
                    delta=[a[0]-b[0] for a,b in zip(reference,final)]
                    if game in au.GAMES:
                        # Check the same VBlank. Two clients poll on different cycles.
                        assert max(map(abs,delta))<1364
                        assert all(abs(a[1]-b[1])<=1 for a,b in zip(reference,final))
                        mixed=(play/'cpu'/game/(mode+'-old-fw-new-sink')/'events').read_text().splitlines()
                        assert reference==[list(map(int,l.split()[1:])) for l in mixed if l.startswith('final ')]
                    else:assert reference==final
                    deltas[mode]=delta
        assert acknowledgements['debug-unified']==acknowledgements['release-unified']
        report['streams'][game].update(final_ack_lines=acknowledgements,delta_clocks=deltas,
              cpu=json.loads((play/(game+'-cpu.json')).read_bytes()))
    report['scope']=('Reuse database-disabled Mesen PRG traces, 7212 frames per cartridge. '
                     'Ten partial NMI conversions, gameplay/STOP/restore, SPI and capture. '
                     'Full 512KiB pin writes and separate debug first/last readback. '
                     'Three generations on each linked ARM and embedded 65816 program with SPI model and fixture tiles. '
                     'Separate menu/FAT tests. No physical FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1343.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    baseline=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=41)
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
            assert manifest['edition']==1344 and manifest['profile']==mode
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
    assert report['edition']==1344 and prior['edition']==1343
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
