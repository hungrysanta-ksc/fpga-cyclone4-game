# SPDX-License-Identifier: MIT
"""Verify the merged MMC3 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1335 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1335 import TREE,HORIZONTAL,VERTICAL,NAME,REPO,OUT,PRIOR
from play_boards1335 import CARTS,GAMES,rom,CAP,SAVE


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1334.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(VERTICAL/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1335,baseline=1334,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,
                headers=json.loads((arm/'headers.json').read_bytes()),
                recent=json.loads((arm/'recent.json').read_bytes()))
    report['menu']={k:next(line for line in (OUT/'trial01'/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def picture(arm,root,key):
    target=root/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    cap=CAP/'extra' if root.name=='extra' else CAP
    shutil.copyfile(cap/'following'/target.name,target)
    chip=GAMES[key]
    pattern=rom(key).read_bytes()[16+(1<<CARTS[chip[0]][1]):]
    result=render(root,key,1335,arm,CARTS,chip,pattern)
    print(key,result['status'],result.get('reference_diff'),flush=True)
    if key=='cup' and root.name!='extra':
        assert result['status']=='capture_rejected'
        assert 'errors=0002000' in result['capture'] and 'objects=128' in result['capture']
        old=(VERTICAL.parent.parent/'replay-1331-cup-vsim.log').read_text()
        assert result['capture'] in old and '# Errors: 0,' in old
        return result
    assert result['reference_pixels']==57344 and result['status']=='match'
    for plan in result['plans'].values():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    scenes=OUT/'trial01'
    prior=VERTICAL.parent.parent
    # Gameplay benches drive the core directly without instantiating the
    # boot loader. The final loader/CDC benches must use the fitted RTL.
    diffs=[f.name for f in (core/TREE).rglob('*') if f.is_file() and
           f.read_bytes()!=(scenes/TREE/f.relative_to(core/TREE)).read_bytes()]
    assert set(diffs)<={'nes_rom_boot.sv','nes_rom_spi.sv','board.sdc'},diffs
    assert (core/TREE/'sink-program.hex').read_bytes()==(VERTICAL/'sink-program.hex').read_bytes()
    report.update(gameplay_trial=scenes.name,loader_changes=sorted(diffs),
        addresses=passed(core,'addresses','393216'),
        boundary=passed(core,'boundary','dual-clock geometry 27 starts 27 retained resumes 27 revoked restarts'),
        saves=json.loads((arm/'slot-checks.json').read_bytes()),
        streams=json.loads((OUT/'streams/report.json').read_bytes()))
    for game in GAMES:
        stream=report['streams'][game]
        assert stream['frames']==7212
        marker=f"MMC3 stream frames=7212 writes={stream['writes']}"
        stream['rtl']=passed(scenes,'stream-'+game,marker)
        stream['original']=passed(scenes,'old-stream-'+game,marker) if game=='gargoyle' else passed(prior,'stream-'+game,marker)
    report['references']={}
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins))
    for suffix,original,ref in [('m4vt',VERTICAL,VERTICAL.parent),('m4sh',HORIZONTAL,OUT/'ref-m4sh')]:
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        for signal,counts in paths(ref).items():
            assert all(a<=b for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
        for new,old in zip(ports(core/'fit'),ports(ref),strict=True):assert not new-old
        delta=final_pins-endpoints(ref)
        assert not delta,delta
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                                          additional_output_pairs=sorted(delta),
                                          unconstrained_setup_hold=paths(ref),no_new_unconstrained_ports=True)
    report['modes']={}
    report['spi_commands']=passed(core,'loader-m4sh','256 SPI snapshot selects')
    for name,(_,p,c,_) in CARTS.items():
        token=f'{TREE} {(1<<p)+(1<<c):08x}'
        report['modes'][name]=dict(loader=passed(core,'loader-'+name,token),
                                  cancel=passed(core,'loader-'+name,'checked launch cancellation'),
                                  registers=passed(core,'registers-'+name,'MMC3 PRG mask'))
    report['reset']={k:passed(core,k,'reset vector and 256 ROM reads') for k in GAMES}
    report['cases']={}
    assert report['saves']['sol']['battery_bytes']==8192
    report['saves']['sol']['source']='1331 archived scene, battery pattern on virtual FAT'
    for key in SAVE:
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        data=(scenes/(key+'-gameplay.bin')).read_bytes()
        assert sha(data)==report['saves'][key]['payload_sha256']
        ref=scenes/'reference' if key=='gargoyle' else prior
        pins=(scenes/(key+'-pins.txt')).read_bytes()
        assert (ref/(key+'-pins.txt')).read_bytes()==pins and len(pins.splitlines())==77151
        report['cases'][key]=dict(frame=frame,picture=picture(arm,scenes,key),legacy_pins_identical=True,
            save=passed(scenes,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
            spi=passed(scenes,key+'-checkpoint','cart SPI 2658 words each way'))
    assert passed(core/'extra','cup','pin capture')
    assert (core/'extra/cup-pins.txt').read_bytes()==(prior/'extra/cup-pins.txt').read_bytes()
    report['additional']=dict(cup=dict(frame=int((CAP/'extra/cup.trace').read_bytes().split(b' ',1)[0]),
        picture=picture(arm,core/'extra','cup'),legacy_pins_identical=True))
    for game in SAVE:
        cross=core/'extra' if game=='cup' else scenes
        acknowledgements={}
        for mode in ('debug','release'):
            for profile in ('unified','legacy'):
                key=mode+'-'+profile
                lines=(cross/'cpu'/game/key/'events').read_text().splitlines()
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
              cpu=json.loads((cross/(game+'-cpu.json')).read_bytes()))
    report['mapper_writes']=sum(trace['writes'] for trace in report['streams'].values())
    report['mapper_windows']=sum(trace['frames']*12 for trace in report['streams'].values())
    report['scope']=('7212 frame-end Mesen bank samples per game replayed on mapper RTL. '
        'Gameplay seeds tested separately from SPI boot. Linked ARM to embedded 65816 uses '
        'modelled SPI and fixture tiles. No physical FPS measurement.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1334.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=49)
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
            assert manifest['edition']==1335 and manifest['profile']==mode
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
    assert report['edition']==1335 and prior['edition']==1334
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in GAMES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
