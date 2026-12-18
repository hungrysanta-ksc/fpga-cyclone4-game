"""Gate the two 1313 archives on the saved transition and the shared-board controls."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile
import check_cart_stage1057 as stage
from check_boards1313 import physical, frame
from check_boards1312 import check
from check_boards1311 import save_pair
from check_cart1102 import menu
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields, execute
from prepare_boards1312 import PROBES, REPO, OUT as PREV
from prepare_boards1313 import OUT, BASE
from package_boards1311 import image, package_pair, passed, sha, timing
from test_boards1312 import CARTS, GAMES, rom


def controls(root,arm,*,edition=1313,encode=None):
    results={}
    for key,(name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        pins=(root/(key+'-pins.txt')).read_bytes()
        assert (b''.join(encode(key)) if encode else (BASE/(key+'-pins.txt')).read_bytes())==pins
        pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                     if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pixels)==57344
        pattern=raw[16+(1<<CARTS[name][1]):]
        replay=passed(root,f'replay-{edition}-'+key,'replay normal=')
        assert replay.endswith('valid=1')
        parts=fields(key,OUT=root,edition=edition)
        plans={}
        for mode in ('debug','release'):
            hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
            p=execute(arm,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
            assert p['valid'] and not p['reconstructed_mismatches'],p
            plans[mode]=p
        save_pair(arm,CARTS[name][0],raw,bool(raw[6]&2),(BASE/(key+'-gameplay.bin')).read_bytes(),baseline=BASE)
        results[key]=dict(replay=replay,planner=plans,slots_both_directions=True)
    return results


def verify(arm,core,fit):
    report=dict(edition=1313,baseline=1312,arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((fit/'verified.json').read_bytes()),profiles={})
    assert all(report['fit'][k]==v for k,v in timing(fit/'fit').items())
    summary=(fit/'fit/board.sta.rpt').read_text(errors='replace').split('; Unconstrained Paths Summary')[1]
    rows={}
    for line in summary.split('; Clock Status Summary')[0].splitlines():
        cols=[v.strip() for v in line.split(';') if v.strip()]
        if len(cols)==3 and cols[1].isdigit() and cols[2].isdigit():
            rows[cols[0]]=list(map(int,cols[1:]))
    assert rows['Illegal Clocks']==rows['Unconstrained Clocks']==[0,0]
    assert rows==json.loads((REPO/'analysis/nes-boards1312.json').read_bytes())['unconstrained_setup_hold']
    report['unconstrained_setup_hold']=rows
    assert (arm/'m4v/sink-program.hex').read_bytes()==(fit/'m4v/sink-program.hex').read_bytes()
    for path in (core/'m4v').rglob('*'):
        if path.is_file():
            assert (fit/'m4v'/path.relative_to(core/'m4v')).read_bytes()==path.read_bytes()
    for name,(_,p,c,_) in CARTS.items():
        proof=passed(core,'loader-'+name,f'm4v {(1<<p)+(1<<c):08x}')
        assert 'REJECT mismatched ROM byte' in (core/f'loader-{name}-vsim.log').read_text(errors='replace')
        report['profiles'][name]=dict(loader=proof,wrong_byte_rejected=True,
                                      registers=passed(core,'registers-'+name,'MMC3 PRG mask'))
    report['menu']={k:next(line for line in (arm/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    report['controls']=controls(core,arm)
    original=OUT/'trial04'
    saved=(original/'f372-gameplay.bin').read_bytes()
    assert len(saved)==21264
    save_pair(arm,0x98,rom('dec').read_bytes(),False,saved,baseline=BASE)
    report['dialogue_slot_both_directions']=True
    report['user_slot']=physical(arm)
    report['after_load']=passed(original,'roundtrip','pin capture')
    report['gameplay']=passed(original,'f372','SAVE STOP cold LOAD 64 fetches 61440 pixels')
    assert 'valid=0 errors=0000000 patcherr=08' in (core/'replay-1313-guard-vsim.log').read_text(errors='replace')
    report['palette_guard']=passed(core,'replay-1313-guard','replay normal=')
    assert report['palette_guard'].endswith('valid=0')
    for key in ('roundtrip','f258','f372','f650'):
        assert sha((original/f'{key}-pins.txt').read_bytes())==sha((core/f'{key}-pins.txt').read_bytes())
    report['frames']={k:frame(core,k,arm) for k in ('roundtrip','f258','f372','f650')}
    report['frames']['slot_first_frame']=report['frames'].pop('roundtrip')
    report['scope']='Physical slot starts black. Later samples use MMC3 Mesen reference NMIs. Separate core, collector, ARM, loader and menu tests. No continuous hardware run or FPS measurement.'
    return report


def package(arm,core,fit):
    report=verify(arm,core,fit)
    prior=json.loads((REPO/'analysis/nes-boards1312.json').read_bytes())
    report['installed_images']=prior['installed_images']
    package_pair(arm,fit,report,work=OUT,source=PREV,archives=prior['archives'],
                 retired=set(),target=set(prior['installed_images']),filename='nes-m4v.bi3',expected_count=64)
    for mode,meta in report['archives'].items():
        with ZipFile(OUT/'handoff'/meta['zip']) as z:
            assert len(z.namelist())==len(json.loads(z.read('manifest.json'))['files'])+2
            assert not any('RESTORE' in k.upper() for k in z.namelist())
    (REPO/'analysis/nes-boards1313.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core,fit=[OUT/s for s in sys.argv[1:4]]
    for action in sys.argv[4:] or ['check','menu','image','package']:
        if action=='check':check(arm,1313)
        elif action=='menu':menu(arm,['m4v'],settle=True,client_root=PROBES)
        elif action=='image':print(image(arm,fit,tree='m4v',filename='nes-m4v.bi3'))
        elif action=='package':package(arm,core,fit)
        elif action=='controls':print(controls(core,arm))
        else:raise ValueError(action)
