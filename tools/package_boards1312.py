"""Gate the shared MMC3 installation on both geometries and all three scenes."""
import json
import shutil
import sys
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

import check_cart_stage1057 as stage
import package_cart1138 as legacy
from check_boards1311 import save_pair
from check_boards1312 import IMAGE
from check_cart1102 import menu
from check_nes_retail_return1054 import run
from check_tenchi1071 import inspect_plans
from package_boards1311 import sha, image, passed, timing, package_pair
from plan_cart1106 import fields, execute
from prepare_boards1312 import OUT, PROBES, REPO, PREV, BASE
from test_boards1312 import CARTS, GAMES, rom, scene


def gameplay(root,key):
    name,crc=GAMES[key]
    board=CARTS[name][0]
    prior=1137 if key=='gun' else 1138
    old=json.loads((REPO/f'analysis/nes-cart{prior}.json').read_bytes())
    record=next(r for r in old['gameplay_roundtrips'] if r['game']==key)
    raw=rom(key).read_bytes()
    ref=OUT/'captures'
    frame=1500 if key=='gun' else 1800
    (root/'following').mkdir(exist_ok=True)
    for i,base in enumerate((ref,ref/'following')):
        trace=(base/(key+'.trace')).read_bytes()
        assert trace.startswith(f'{frame+i} '.encode())
        if key!='gun':
            assert trace==(ref/(key+'-raw.trace')).read_bytes().split(b'END_FIRST_NMI')[i]
        assert trace.endswith((base/(key+'.png')).read_bytes())
    shutil.copyfile(ref/'following'/(key+'.png'),root/'following'/(key+'.png'))
    data=(root/(key+'-gameplay.bin')).read_bytes()
    assert len(data)==21264 and data!=scene(key)
    restored=passed(root,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
    spi=passed(root,key+'-checkpoint','cart SPI 2658 words each way')
    replay=passed(root,'replay-1312-'+key,'replay normal=')
    assert replay.endswith('valid=1')
    status=fields(key,OUT=root,edition=1312)
    objects=legacy.sprites(key,status,root=root,edition=1312)
    pins=(root/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    n,diff=legacy.compare_picture(root,key)
    assert n==len(pixels)
    edge=None
    if key=='wood':
        # Wario's bottom blanking varies by boot. Always require the same
        # gameplay bytes and complete pin trace on the original vertical RTL.
        baseline=root/'legacy'
        original=PROBES/'nes-cart1138/fit-m4lv/inputs'
        for path in original.rglob('*'):
            if path.is_file():
                assert path.read_bytes()==(baseline/'m4lv'/path.relative_to(original)).read_bytes()
        assert (baseline/'wood-gameplay.bin').read_bytes()==data
        assert (baseline/'wood-pins.txt').read_bytes()==pins
        assert passed(baseline,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')==restored
        writes=[tuple(map(int,line.split())) for line in (ref/'wood-mask.trace').read_text().splitlines()]
        assert [f for f,y,x,v in writes]==list(range(1800,1891))
        assert {y for f,y,x,v in writes}=={215,216} and all(v==0 for f,y,x,v in writes)
        assert all(a[1]!=b[1] for a,b in zip(writes,writes[1:]))
        off=next((int(y,16),int(x,16)) for _,bits,y,x,c in map(bytes.split,pins.splitlines())
                 if not int(bits[-201:-193],2)&24)
        assert off[0] in (215,216) and 200<=off[1]<=225
        if diff:
            assert off[0]==216 and 200<=diff[0][0]<=225
            assert diff==[(x,215,b'19','0x0') for x in range(diff[0][0],256)],diff[:6]
        edge=dict(legacy_same_seed_pins=True,legacy_same_seed_save=True,
                  rtl_disable=off,reference_first_x=diff[0][0] if diff else None,
                  separate_boot_mask_samples=len(writes),
                  historical_reference_diff=len(old['display'][key]['reference_differences']))
    else:
        assert not diff,diff[:6]
    pattern=raw[16+(1<<CARTS[name][1]):]
    assert len(pattern)==262144
    plans={}
    battery={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(root,mode,key,status,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
        if key=='wood':
            with patch.object(legacy,'OUT',root):
                battery[mode]=legacy.battery(key,mode,data)
    assert plans['debug']==plans['release']
    save_pair(root,board,raw,bool(raw[6]&2),data,baseline=BASE)
    if sha(data)==record['saved_sha256']:
        assert restored==record['trace'][-1]
        assert battery==record.get('battery_reloaded',{})
        assert all(old['display'][key]['sprites'][k]==v for k,v in objects.items())
    previous=(PROBES/f'nes-cart{prior}'/(key+'-gameplay.bin')).read_bytes()
    assert sha(previous)==record['saved_sha256']
    if previous!=data:
        save_pair(root,board,raw,bool(raw[6]&2),previous,baseline=BASE)
    return dict(crc32=f'{crc:08x}',nmi=frame,restore=restored,spi=spi,replay=replay,
                saved_bytes=len(data),saved_sha256=sha(data),archived_save_equal=data==previous,
                bottom_edge=edge,
                pin_sha256=sha(pins),sprites=objects,reference_pixels=n,reference_diff=len(diff),
                planner=plans,battery_sha256=battery,slot_both_directions=True)


def verify(root):
    report=dict(edition=1312,baseline=1311,arm=json.loads((root/'checks.json').read_bytes()),
                fit=json.loads((root/'verified.json').read_bytes()),profiles={},games={})
    timing_now=timing(root/'fit')
    assert all(report['fit'][k]==v for k,v in timing_now.items())
    summary=(root/'fit/board.sta.rpt').read_text(errors='replace').split('; Unconstrained Paths Summary')[1]
    rows={}
    for line in summary.split('; Clock Status Summary')[0].splitlines():
        cols=[v.strip() for v in line.split(';') if v.strip()]
        if len(cols)==3 and cols[1].isdigit() and cols[2].isdigit():
            rows[cols[0]]=list(map(int,cols[1:]))
    assert rows['Illegal Clocks']==rows['Unconstrained Clocks']==[0,0]
    report['unconstrained_setup_hold']=rows
    assert (root/'m4v/sink-program.hex').read_bytes()==(PROBES/'nes-cart1137/fit-c-m4sv/inputs/sink-program.hex').read_bytes()
    for name,(board,p,c,_) in CARTS.items():
        report['profiles'][name]=dict(board=board,prg=1<<p,chr=1<<c,
            loader=passed(root,'loader-'+name,f'm4v {(1<<p)+(1<<c):08x}'),
            registers=passed(root,'registers-'+name,'MMC3 PRG mask'))
    report['menu']={k:next(line for line in (root/f'menu-{k}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',root):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    for key in GAMES:
        report['games'][key]=gameplay(root,key)
    return report


def audit(root,report):
    retired={'nes-m4sv.bi3','nes-m4lv.bi3'}
    for mode in ('debug','release'):
        info=report['archives'][mode]
        archive=OUT/'handoff'/info['zip']
        assert sha(archive.read_bytes())==info['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            assert manifest['edition']==1312 and manifest['profile']==mode
            hashes=manifest['files']
            assert z.read('README-KO.txt')==(REPO/'docs/nes-boards1312.ko.md').read_bytes()
            assert len(z.namelist())==len(hashes)+2 and not retired.intersection(hashes)
            assert sum(k.startswith('nes-') and k.endswith('.bi3') for k in hashes)==64
            assert all(sha(z.read('sd2snes/'+k))==v for k,v in hashes.items())
            assert hashes['firmware.stm']==sha((root/mode/'link/src/obj-nes-100/firmware.stm').read_bytes())
            assert hashes['nes-m4v.bi3']==report['fit']['image_sha256']
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE,m4_v1=True)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|retired):
            assert run(board,root,1,installed=tree,**args)['menu_released']
        assert run(board,root,1,installed=(set(hashes)|retired)-{'nes-m4v.bi3'},
                   **args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=3,
                                release_mock_overlay=3,missing_rejected_before_start=3)


def package(root):
    report=verify(root)
    retired={'nes-m4sv.bi3','nes-m4lv.bi3'}
    prior=json.loads((REPO/'analysis/nes-boards1311.json').read_bytes())
    # Each consolidation step consumes only the previous verified inventory
    # and the small set of names being replaced in this round.
    with ZipFile(PREV/'handoff'/prior['archives']['debug']['zip']) as z:
        names=json.loads(z.read('manifest.json'))['files']
    target={k for k in names if k.startswith('nes-') and k.endswith('.bi3')}
    assert len(target)==65 and retired<=target and 'nes-m4v.bi3' not in target
    target=(target-retired)|{'nes-m4v.bi3'}
    report['merged_images']={'nes-m4v.bi3':sorted(retired)}
    report['installed_images']=sorted(target)
    package_pair(root,root,report,work=OUT,source=PREV,archives=prior['archives'],
                 retired=retired,target=target,filename='nes-m4v.bi3',expected_count=64)
    audit(root,report)
    report['scope']=('One post-start scene per ROM. Mesen reference, RTL save/STOP/cold load, '
                     'ARM planner and virtual FAT, SPI and 65816 menu tested separately. No physical FPS.')
    (REPO/'analysis/nes-boards1312.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    root=OUT/sys.argv[1]
    for action in sys.argv[2:] or ['image','menu','package']:
        if action=='image':
            image(root,root,tree='m4v',filename='nes-m4v.bi3')
        elif action=='menu':
            menu(root,['m4v'],settle=True,client_root=PROBES)
        elif action=='package':
            package(root)
        elif action=='audit':
            audit(root,json.loads((REPO/'analysis/nes-boards1312.json').read_bytes()))
        else:
            raise ValueError(action)
