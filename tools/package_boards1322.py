# SPDX-License-Identifier: MIT
"""Check mirroring, ROM routing, save continuity and both installers."""
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
import check_boards1316 as wave
import check_boards1321 as boss
import check_boards1319 as slots
import package_cart1138 as battery_check
from check_boards1322 import BASE,IMAGE,RETIRED
from check_nes_retail_return1054 import run
from check_tenchi1071 import inspect_plans
from plan_cart1106 import fields,execute
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths
from prepare_boards1322 import TREE,H,V,NAME,REPO,OUT,PRIOR,PROBES
from test_boards1322 import CARTS,GAMES,game,rom,vert,GUARDS

sample=OUT/'trial01'
play=OUT/'trial03'
full=('f310','uninvited','gun','chip2','arma')
waves=tuple('f'+str(n) for n in (230,240,260,280,295,310,339,350,370,372,480))


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1321.json').read_bytes())
    target=(set(prior['installed_images'])-RETIRED)|{NAME}
    fit=image(arm,core,tree=TREE,filename=NAME)
    now=paths(core/'fit')
    assert now['Unconstrained Clocks']==[0,0]
    for k,counts in paths(H.parent/'fit').items():
        assert all(x<=y for x,y in zip(now[k],counts)),(k,now[k],counts)
    for current,previous in zip(ports(core/'fit'),ports(H.parent/'fit'),strict=True):
        assert not current-previous,current-previous
    changed=[]
    for f in (core/TREE).rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(core/TREE)
        if f.read_bytes()!=(H/rel).read_bytes():changed.append(rel.as_posix())
        if rel.as_posix()=='rtl/ppu.sv':
            original=(sample/TREE/rel).read_bytes()
            assert original.count(b'.power_up_uninitialized("TRUE")')==6
            assert f.read_bytes()==original.replace(b'.power_up_uninitialized("TRUE")',
                                                    b'.power_up_uninitialized("FALSE")')
        elif rel.as_posix() not in ('nes_rom_boot.sv','board.sdc'):
            assert f.read_bytes()==(sample/TREE/rel).read_bytes(),rel
        assert f.read_bytes()==(play/TREE/rel).read_bytes(),rel
    for small in (False,True):
        for addr in range(1<<20):
            assert (addr<(0x60000 if small else 0x80000))==(
                not addr>>19 and not (small and (addr>>17)&3==3))
    report=dict(edition=1322,baseline=1321,arm_trial=arm.name,core_trial=core.name,
                installed_images=sorted(target),arm=json.loads((arm/'checks.json').read_bytes()),
                file_choices=json.loads((arm/'routes.json').read_bytes()),fit=fit,rtl_changes=sorted(changed),
                unconstrained_setup_hold=now,address_cases=2<<20)
    report['loader']={}
    for name,(_,p,c,_) in CARTS.items():
        report['loader'][name]=[passed(play,'loader-'+name,f'm4u {(1<<p)+(1<<c):08x}'),
                                passed(play,'registers-'+name,'MMC3 PRG mask')]
    report['menu']={k:next(line for line in (play/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def saves(arm):
    result=dict(slots=dict(joe=boss.physical(arm),dec=wave.physical(arm)),compatibility={})
    for key,(name,crc) in GAMES.items():
        prev=(PROBES/'nes-window1312/trial01' if key in vert.GAMES else
              PROBES/'nes-window1320'/('trial04' if name=='m4sc' else 'trial02'))
        data=(prev/(key+'-gameplay.bin')).read_bytes()
        with patch.multiple(slots,GAMES=GAMES,CARTS=CARTS,rom=rom,BASE=BASE):
            slots.saves(arm,key,data)
        info=result['compatibility'][key]=dict(crc32=f'{crc:08x}',legacy_payload=sha(data),
                                              bidirectional=True)
        if rom(key).read_bytes()[6]&2:
            test=data if len(set(data[-8192:]))>1 else bytes((i^(i>>8))&255 for i in range(8192))
            with patch.multiple(battery_check,OUT=arm,GAMES=GAMES,CARTS=CARTS,rom=rom):
                for mode in ('debug','release'):
                    assert battery_check.battery(key,mode,test)==sha(test[-8192:])
            info['battery_bytes']=8192
    (arm/'slot-checks.json').write_text(json.dumps(result,indent=2))


def picture(arm,root,key):
    k=game(key)
    ref=V.parent if k in vert.GAMES else PRIOR/'trial05'
    original='f460' if key=='boss460' else key
    def samples(path,scene):
        return [(gap,y,x,c) for gap,_,y,x,c in map(bytes.split,(path/(scene+'-pins.txt')).read_bytes().splitlines())]
    pins=samples(root,key)
    assert pins==samples(ref,original),key
    capture=passed(root,'replay-1322-'+key,'replay normal=')
    assert capture.endswith('valid=1'),capture
    parts=fields(key,OUT=root,edition=1322)
    if k in vert.GAMES:
        assert parts==fields(key,OUT=ref,edition=1316)
    if key in waves:
        with patch.object(wave,'fields',lambda k,**kw:fields(k,OUT=root,edition=1322)):
            result=wave.frame(root,arm,key)
        before=json.loads((REPO/'analysis/nes-boards1316.json').read_bytes())['frames'][key]
        assert json.loads(json.dumps(result))=={k:before[k] for k in result}
        return dict(result,capture=capture)
    pixels=bytes(int(c,16) for _,y,x,c in pins if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344 and len(parts[4])==224
    offset=16+(1<<CARTS[GAMES[k][0]][1])
    plans={}
    for mode in ('debug','release'):
        delta=[]
        hook=inspect_plans({key:pixels},rom(k).read_bytes()[offset:],explicit_alt=True,differences=delta)
        r=execute(arm,mode,key,parts,CARTS=CARTS,GAMES={key.split('-')[0]:GAMES[k]},
                  inspect_frame=boss.verify_layers(hook) if key=='boss460' else hook)
        print(key,mode,r,delta[:4],flush=True)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0 and not delta
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(pixels=len(pixels),arm=plans,capture=capture)


def samples(arm):
    result={}
    for key in (*vert.GAMES,*waves):
        if key in full and key in waves:continue
        result[key]=picture(arm,sample,key)
    (arm/'samples.json').write_text(json.dumps(result,indent=2))


def verify(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    report.update(json.loads((arm/'slot-checks.json').read_bytes()))
    scenes=report['scenes']=json.loads((arm/'samples.json').read_bytes())
    for key in ('boss460','joe-start'):
        passed(play,key,'pin capture')
        scenes[key]=picture(arm,play,key)
    report['new_replays']={}
    # A first pause at boot is required before the slot can be read.
    trace=(play/'chip2-vsim.log').read_text(errors='replace')
    assert 'SCENE first instruction=01c00348' in trace
    report['chip2_first_fetch']='01c00348'
    report['guards']={}
    for key in (*GUARDS,'overflow'):
        log='replay-1322-'+key
        check=passed(play,log,'replay normal=')
        if key=='edge':
            assert check.endswith('valid=1') and 'raw=7' in check
        else:
            assert 'errors=0000000 patcherr=08' in (play/(log+'-vsim.log')).read_text(errors='replace')
            assert check.endswith('valid=0')
        report['guards'][key]=check
    for key in full:
        scenes[key]=picture(arm,play,key)
        name=GAMES[game(key)][0]
        prev=(play/'reference' if key=='f310' else PROBES/'nes-window1312/trial01' if key=='gun'
              else PROBES/'nes-window1320'/('trial04' if name=='m4sc' else 'trial02'))
        data=(play/(key+'-gameplay.bin')).read_bytes()
        assert data==(prev/(key+'-gameplay.bin')).read_bytes()
        if key=='f310':
            assert (play/'f310-pins.txt').read_bytes()==(prev/'f310-pins.txt').read_bytes()
            report['wave_right_reference']=passed(prev,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels')
            with patch.multiple(slots,GAMES=GAMES,CARTS=CARTS,rom=rom,BASE=BASE):
                slots.saves(arm,'dec',data)
        report['new_replays'][key]=dict(save=passed(play,key,'SAVE STOP cold LOAD 64 fetches 61440 pixels'),
           spi=passed(play,key+'-checkpoint','cart SPI 2658 words each way'),identical_state=sha(data))
    report['scope']='Sampled game NMIs and collector replays, ARM planning, FatFS, SPI and menu checked separately. No hardware FPS measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1321.json').read_bytes())
    report=verify(arm,core)
    target=set(report['installed_images'])
    assert target==(set(prior['installed_images'])-RETIRED)|{NAME}
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=RETIRED,target=target,filename=NAME,expected_count=60)
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            assert manifest['edition']==1322 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|RETIRED):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(set(hashes)|RETIRED)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1322.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','saves','samples','package']:
        if action in ('saves','samples'):
            {'saves':saves,'samples':samples}[action](arm)
            continue
        {'setup':setup,'package':package}[action](arm,core)
