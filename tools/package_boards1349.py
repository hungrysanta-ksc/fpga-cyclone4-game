# SPDX-License-Identifier: MIT
"""Verify the merged VRC4 image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1349 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render,compare_picture
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1349 import MODES,TREE,SMALL,LARGE,NAME,REPO,OUT,PRIOR,BASE
from play_boards1349 import CARTS,GAMES,rom,SCENES,ORIG,short,SAVE
from plan_cart1106 import fields


def review():
    """Compare both completed steps against the last 40-image package."""
    records={n:json.loads((REPO/f'analysis/nes-boards{n}.json').read_bytes())
             for n in (1345,1347,1348)}
    report={}
    for mode in ('debug','release'):
        stages=[]
        before={}
        for n,d in records.items():
            meta=d['archives'][mode]
            path=OUT.parent/f'nes-window{n}/handoff'/meta['zip']
            assert sha(path.read_bytes())==meta['sha256']
            with ZipFile(path) as z:
                files={k:z.read('sd2snes/'+k) for k in d['installed_images']}
                assert sum(map(len,files.values()))==meta['image_bytes']
            assert d['arm'][mode]['ids']==records[1345]['arm'][mode]['ids']
            if before:
                old=set(before)-set(files)
                new=set(files)-set(before)
                assert old==set(d['storage']['retired_bytes']) and len(new)==1
                assert all(before[k]==files[k] for k in files.keys()&before.keys())
                assert all(p['new_reference_differences']==0 for p in d['pictures'].values())
                assert len(d['saves'])==4 and all(s['bidirectional'] for s in d['saves'].values())
                for scene in d['cases'].values():
                    assert scene['final_ack'][mode+'-legacy']==scene['final_ack'][mode+'-unified']
                stages.append(dict(edition=n,images=len(files),added=sorted(new),removed=sorted(old),
                                   saved_bytes=sum(map(len,before.values()))-meta['image_bytes'],
                                   LAB=d['fit']['LAB'],M9K=d['fit']['M9K'],hardware_games_user_confirmed=4))
            before=files
        report[mode]=stages
        assert sum(x['saved_bytes'] for x in stages)==784441
    return report


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1348.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=False)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(LARGE/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1349,baseline=1348,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,
                recent=json.loads((arm/'recent.json').read_bytes()))
    report['review']=review()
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
    game=SCENES[key]
    cap=ORIG[game].CAP
    shutil.copyfile(cap/'following'/target.name,target)
    p=CARTS[GAMES[game][0]][1]
    pattern=rom(game).read_bytes()[16+(1<<p):]
    legacy=ORIG[game].OUT/'trial01'
    edition=1325 if game in short.GAMES else 1332
    previous=render(legacy,key,edition,BASE,CARTS,GAMES[game],pattern)
    result=render(root,key,1349,arm,CARTS,GAMES[game],pattern)
    assert result['status'] in ('match','reference_diff') and result==previous
    n,diff=compare_picture(root,key)
    assert compare_picture(legacy,key)==(n,diff)
    assert all(plan['reconstructed_pixels']==57344 and plan['reconstructed_mismatches']==0
               for plan in result['plans'].values())
    result['same_as_1348']=True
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
    for name,original in [('v4u',SMALL),('v4l',LARGE)]:
        ref=OUT/('ref-'+name)
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        old=paths(ref)
        extra=final_pins-endpoints(ref)
        assert ports(core/'fit')==ports(ref)
        for signal,counts in old.items():
            assert all(a<=b for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
        report['references'][name]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                    additional_samples=sorted(extra),removed_samples=sorted(endpoints(ref)-final_pins),
                    unconstrained_setup_hold=old)
        assert (core/TREE/'sink-program.hex').read_bytes()==(original/'sink-program.hex').read_bytes()
    for f in (core/TREE).rglob('*'):
        if f.is_file():
            assert f.read_bytes()==(core/'fit'/'inputs'/f.relative_to(core/TREE)).read_bytes()
    assert not final_pins-(endpoints(OUT/'ref-v4l') | endpoints(OUT/'ref-v4u'))
    report['profiles']={}
    for name,p in MODES.items():
        assert CARTS[name][:3]==(p.identity,p.bits,p.bits)
        report['profiles'][name]=dict(**p._asdict(),debug_begin=p.geometry+2,release_begin=p.geometry+3)
    report['geometry_vectors']=json.loads((arm/'geometry.json').read_bytes())
    assert report['geometry_vectors']==dict(debug=353,release=353)
    report['full_load']={name:passed(core,'full-load-'+name,str(2<<CARTS[name][1])+' writes')
                         for name in ('v23s','v23l')}
    report['modes']={name:passed(core,'boot-'+name,'1349 debug and fast boot') for name in CARTS}
    report['registers']={name:passed(core,'registers-'+name,'VRC short=') for name in CARTS}
    report['addresses']=passed(core,'addresses','786432 loader and independent readback offsets')
    report['boundary']=passed(core,'boundary','dual-clock geometry 36 starts 36 retained resumes 36 revoked restarts')
    report['streams']={k:passed(core,'stream-'+k,'VRC stream writes=') for k in GAMES}
    report['cold']={k:[passed(core,k,'pin capture'),passed(core,'replay-1349-'+k,'replay normal=')] for k in GAMES}
    report['edge']=passed(core,'edge-gradius18','replay normal=')
    # The large-only reference cannot represent this small-board input.
    # Confirm the reason, then require the merged path to preserve an injected change.
    before=(core/'prior-gradius18-vsim.log').read_text(errors='replace')
    after=(core/'edge-gradius18-vsim.log').read_text(errors='replace')
    assert 'valid=0 errors=0000000 patcherr=08' in before
    assert 'PATCH y=214 mask=0e' in after and 'valid=1 errors=0000000 patcherr=00' in after
    report['edge_control']=dict(large_only=passed(core,'prior-gradius18','replay normal='),
                                patch_error=8,merged_injected_row=214,mask=14)
    report['cases']={}
    for key,game in SCENES.items():
        legacy=ORIG[game].OUT/'trial01'
        raw=(ORIG[game].CAP/(key+'.trace')).read_bytes()
        info=report['cases'][key]=dict(input_sha256=sha(raw),frame=int(raw.split()[0]))
        pins=(core/(key+'-pins.txt')).read_bytes()
        assert pins==(legacy/(key+'-pins.txt')).read_bytes()
        old=fields(key,OUT=legacy,edition=1325 if game in short.GAMES else 1332)
        assert fields(key,OUT=core,edition=1349)==fields(key,OUT=core/'screen',edition=1349)==old
        assert len(pins.splitlines())==77151
        info.update(pin_samples=77151,pin_sha256=sha(pins),
                    replay=passed(core,'replay-1349-'+key,'replay normal='))
        assert 'valid=1' in info['replay']
        if key!=game+str(SAVE[game]):
            info['capture']=passed(core,key,'pin capture')
            continue
        data=(core/(key+'-gameplay.bin')).read_bytes()
        assert data==(legacy/(key+'-gameplay.bin')).read_bytes()
        assert len(data)==8*MODES[GAMES[game][0]].words
        assert sha(data)==report['saves'][game]['gameplay_payload']
        info.update(save=passed(core,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
                    identical_legacy_payload=True,
                    spi=passed(core,key+'-checkpoint',f'cart SPI {len(data)//8} words each way'))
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
    report['pictures']={k:picture(arm,core,k) for k in SCENES}
    assert all(r['same_as_1348'] for r in report['pictures'].values())
    report['stream_scope']='Archived 120 s samples. Parodius has no pair for second 44. IRQ phases tested separately.'
    report['reconstruction_scope']='Compare the same scene against the legacy output and Mesen. No full controller sequence replay.'
    report['scope']=('Five games, ten partial Mesen NMI conversions from the 1325/1332 archives. Five gameplay saves. '
                     'Legacy pin reference and combined RTL game/STOP/restore, SPI and capture. Both physical sizes, all byte write strobes, '
                     'separate debug boundary readbacks. Three generations on each linked ARM and embedded '
                     '65816 program with SPI model and fixture tiles. Separate menu/FAT tests. No physical FPS claim.')
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1348.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    with ZipFile(PRIOR/'handoff'/prior['archives']['release']['zip']) as z:
        old={key:z.getinfo('sd2snes/'+key).file_size for key in sorted(RETIRED)}
    report['storage']=dict(retired_bytes=old,saved_bytes=sum(old.values())-report['fit']['image_bytes'])
    baseline=json.loads((REPO/'analysis/nes-board-plan1311.json').read_bytes())['archives']
    report['storage']['by_mode']={}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=37)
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
            assert manifest['edition']==1349 and manifest['profile']==mode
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
    assert report['edition']==1349 and prior['edition']==1348
    (REPO/f"analysis/nes-boards{report['edition']}.json").write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
