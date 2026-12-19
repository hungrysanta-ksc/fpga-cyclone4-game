# SPDX-License-Identifier: MIT
"""Verify the shared latch image and prepare the debug/release SD roots."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1327 import IMAGE,RETIRED
from check_nes_retail_return1054 import run
from compare_cart120 import render
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths,timing
from prepare_boards1327 import TREE,AX,UX,NAME,REPO,OUT,PRIOR
from play_boards1327 import CARTS,GAMES,rom,CAP,SCENES,OLD


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1325.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME,chr_sram=True)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(UX/rel).read_bytes():changed.append(rel.as_posix())
    report=dict(edition=1327,baseline=1325,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,
                saves=json.loads((arm/'slot-checks.json').read_bytes()))
    report['menu']={k:next(line for line in (core/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def legacy(game):
    edition={'rash':1147,'hera':1145}.get(game,1129)
    return json.loads((REPO/f'analysis/nes-cart{edition}.json').read_bytes())


def picture(arm,root,key):
    target=root/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(CAP/'following'/target.name,target)
    game=SCENES[key]
    chip=GAMES[game]
    result=render(root,key,1327,arm,CARTS,chip,(root/(key+'-gameplay.bin')).read_bytes()[784:8976])
    print(key,result,flush=True)
    assert result['status']=='match'
    assert result['reference_pixels']==57344 and result['reference_diff']==0
    if game in ('rash','hera'):
        assert result['pin_sha256']==legacy(game)['display'][key]['pin_sha256']
    for mode,plan in result['plans'].items():
        assert plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
    return result


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    # The full-game testbench compiles none of the plan SPI endpoint.
    # Require byte-identical inputs for every other module before sharing its replay.
    scenes=OUT/'trial01'
    def inputs(tree):
        return {p.relative_to(tree).as_posix():sha(p.read_bytes()) for p in tree.rglob('*') if p.is_file()}
    a,b=inputs(scenes/TREE),inputs(core/TREE)
    assert a.keys()==b.keys()
    assert [f for f in a if a[f]!=b[f]]==['nes_plan_spi200.sv']
    report['gameplay_trial']=scenes.name
    report['decoder']=passed(core,'decoder','E8-EB decode 256 opcodes and cancel')
    report['streams']=json.loads((OUT/'streams/report.json').read_bytes())
    for k in GAMES:
        vector=report['streams'][k]
        vector['rtl']=passed(core,'stream-'+k,f"latch stream frames=7212 writes={vector['writes']}")
    report['references']={}
    def endpoints(d):
        rows=set((d/'outputs1327.tsv').read_text().splitlines())
        assert len(rows)>5000 and {s.split()[0] for s in rows}=={'setup','hold'}
        return rows
    final_pins=endpoints(core/'fit')
    report['output_probe']=dict(register_pin_pairs_including_checks=len(final_pins),
                                trial01_extra_vs_ux=sorted(endpoints(scenes/'fit')-endpoints(OUT/'ref-ux')))
    for suffix,original in [('ax',AX),('ux',UX)]:
        ref=OUT/('ref-'+suffix)
        for f in original.rglob('*'):
            if f.is_file():assert f.read_bytes()==(ref/'inputs'/f.relative_to(original)).read_bytes()
        rbf=(ref/'board.rbf').read_bytes()
        assert rbf==(original.parent/'board.rbf').read_bytes()
        for signal,counts in paths(ref).items():
            assert all(a<=b for a,b in zip(report['unconstrained_setup_hold'][signal],counts,strict=True))
        for new,old in zip(ports(core/'fit'),ports(ref),strict=True):assert not new-old
        assert not final_pins-endpoints(ref)
        report['references'][suffix]=dict(rbf_sha256=sha(rbf),fit=timing(ref),
                                          unconstrained_setup_hold=paths(ref),no_new_unconstrained_ports=True)
    report['modes']={}
    for name,(_,p,c,_) in CARTS.items():
        token=f'{TREE} {1<<p:08x}'
        report['modes'][name]=dict(loader=passed(core,'loader-'+name,token),
                                  registers=passed(core,'registers-'+name,'AxROM' if name=='ax256' else 'UxROM'))
    report['cases']={}
    for key,game in SCENES.items():
        frame=int((CAP/(key+'.trace')).read_bytes().split(b' ',1)[0])
        data=(scenes/(key+'-gameplay.bin')).read_bytes()
        ref=next(r for r in legacy(game)['gameplay_roundtrips'] if r['game']==game)
        assert sha(data)==report['saves'][game]['legacy_payload']==ref['saved_sha256']
        assert data==(OLD[key]/(key+'-gameplay.bin')).read_bytes()
        report['cases'][key]=dict(frame=frame,picture=picture(arm,scenes,key),
            save=passed(scenes,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
            spi=passed(scenes,key+'-checkpoint','cart SPI 2658 words each way'))
    report['scope']='7212 frames per title. Mapper writes replayed in order without idle cycles. Selected gameplay checkpoints with the same CPU/PPU and mapper sources. SystemVerilog restore, SPI, linked ARM and 65816 menu tested separately. No physical FPS measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1325.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=56)
    installed={}
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            installed[mode]=set(hashes)
            assert manifest['edition']==1327 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    assert installed['debug']==installed['release']
    files=installed['release']
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (files,files|RETIRED):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(files|RETIRED)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1327.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        if action in SCENES:
            picture(arm,core,action)
        else:
            {'setup':setup,'package':package}[action](arm,core)
