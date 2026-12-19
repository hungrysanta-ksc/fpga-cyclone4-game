# SPDX-License-Identifier: MIT
"""Verify the combined horizontal board on saved and post-START scenes."""
import json
import sys
from collections import defaultdict
from unittest.mock import patch
from zipfile import ZipFile

import check_cart_stage1057 as stage
from check_boards1320 import IMAGE,RETIRED
from check_boards1321 import frame,physical,old,suite
from check_nes_retail_return1054 import run
from package_boards1311 import image,package_pair,passed,sha
from package_boards1320 import ports,paths
from prepare_boards1311 import REPO
from test_boards1321 import BASE,OUT,PRIOR,GAMES,CARTS,rom

NAME='nes-m4h.bi3'
BOSS=('f340','f390','f460','f680')
previous=PRIOR/'trial02'
play=OUT/'trial04'
display=OUT/'trial05'


def capture(root,key,valid):
    log=(root/f'replay-1321-{key}-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and '** Fatal' not in log
    row,=[x for x in log.splitlines() if x.startswith('# CAPTURE pins=')]
    assert 'owned=1 valid='+('1 errors=0000000 patcherr=00' if valid else '0 errors=0000000 patcherr=08')+' rows=224' in row,row
    return row[2:]


def setup(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1320.json').read_bytes())
    image(arm,core,tree='m4h',filename=NAME)
    report=dict(edition=1321,baseline=1320,arm_trial=arm.name,core_trial=core.name,
                installed_images=prior['installed_images'],arm=json.loads((arm/'checks.json').read_bytes()),
                fit=json.loads((core/'verified.json').read_bytes()),slot=physical(arm))
    # ROM_ADDR[17] corresponds to byte address bit 19, always low on
    # validated PRG and CHR accesses. Its unused counter path is gone.
    diffs=[(a-b,b-a) for a,b in zip(ports(core/'fit'),ports(PRIOR/'trial04/fit'),strict=True)]
    assert all(not new and gone<={'ROM_ADDR[17]'} for new,gone in diffs)
    assert 'Pin "ROM_ADDR[17]" is stuck at GND' in (core/'fit/map.log').read_text(errors='replace')
    report['removed_unconstrained_ports']=sorted(set().union(*(gone for _,gone in diffs)))
    now=report['unconstrained_setup_hold']=paths(core/'fit')
    for k,counts in paths(PRIOR/'trial04/fit').items():
        assert all(x<=y for x,y in zip(now[k],counts))
    assert now['Unconstrained Clocks']==[0,0]
    changed=[]
    for f in BASE.rglob('*'):
        if not f.is_file():continue
        rel=f.relative_to(BASE)
        data=(core/'m4h'/rel).read_bytes()
        if data!=f.read_bytes():changed.append(rel.as_posix())
        if rel.as_posix()!='nes_rom_boot.sv':
            assert data==(display/'m4h'/rel).read_bytes()
        if rel.as_posix() not in ('nes_native_raster181.sv','nes_rom_boot.sv'):
            assert data==(play/'m4h'/rel).read_bytes()
    report['rtl_changes']=sorted(changed)
    assert sorted(changed)==['nes_native_compact181.sv','nes_native_frame201.sv',
                             'nes_native_raster181.sv','nes_rom_boot.sv','nes_rom_loader.sv']
    for small in (False,True):
        for addr in range(0x60000 if small else 0x80000):
            is_chr=bool(addr&0x40000 or (small and addr&0x20000))
            native=(is_chr<<21) | ((addr&0x3ffff) ^ ((small and is_chr)<<17))
            assert native==((1<<21)+addr-(0x20000 if small else 0x40000) if is_chr else addr)
    report['address_cases']=0xe0000
    report['capture_trial']=display.name
    report['save_trial']=play.name
    (core/'setup.json').write_text(json.dumps(report,indent=2))


def checks(arm,core):
    report=json.loads((core/'setup.json').read_bytes())
    report['loader']={}
    for name,(board,p,c,_) in CARTS.items():
        report['loader'][name]=[passed(core,'loader-'+name,f'm4h {(1<<p)+(1<<c):08x}'),
                                passed(core,'registers-'+name,'MMC3 PRG mask')]
    report['menu']={k:next(line for line in (play/f'menu-{k}.log').read_text(errors='replace').splitlines()
                           if line.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    with patch.object(stage,'OUT',arm):
        stage.long_run()
        stage.reset_exit(direct_gpio=True)
    report['release_timer_and_reset']=True
    report['file_choices']={mode:old.compare_routes(arm,mode,set(report['installed_images']),
                           baseline=previous,replacements={}) for mode in ('debug','release')}
    assert report['file_choices']['debug']==report['file_choices']['release']
    assert report['file_choices']['debug']['changed']==0
    return report


def verify(arm,core):
    report=checks(arm,core)
    assert (arm.name,core.name)==(report['arm_trial'],report['core_trial'])
    writes=defaultdict(list)
    for line in (OUT/'registers.txt').read_text().splitlines():
        f,y,x,reg,v,s=map(int,line.split())
        if reg==0x2001 and y<191:writes[f].append((y,v))
    assert sorted(writes)==list(range(337,850))
    for seq in writes.values():
        assert seq==[(48,16),(seq[1][0],24),(seq[1][0]+33,16),(154,24)]
    report['mask_sequence']=dict(first=337,last=849,frames=len(writes),writes_per_frame=4)
    report['overflow_guard']=capture(display,'overflow',False)
    report['save']=passed(play,'f460','SAVE STOP cold LOAD')
    report['spi']=passed(play,'checkpoint','cart SPI')
    report['slot_replay']=passed(play,'slot','pin capture')
    with suite(),patch.object(old,'BASE',previous):
        old.saves(arm,'joe',(play/'f460-gameplay.bin').read_bytes())
    report['scenes']={}
    for key in (*BOSS,'slot','joe-start',*GAMES):
        capture(display,key,True)
        r=report['scenes'][key]=frame(display,arm,key)
        if key in BOSS:
            base=OUT/'base'
            assert (display/(key+'-pins.txt')).read_bytes()==(base/(key+'-pins.txt')).read_bytes()
            r['before']=capture(base,key,False)
            r['before_requests']=(base/f'replay-1321-{key}-vsim.log').read_text(errors='replace').count('raster=')
            assert r['mesen_diff']<=5 and set(r['mesen_lines'])<={191}
            if key in ('f460','f680'):r['before_merge']=capture(OUT/'old',key,False)
        if key in ('slot','f460'):
            assert (display/(key+'-pins.txt')).read_bytes()==(play/(key+'-pins.txt')).read_bytes()
    report['scope']='NMI-based Right replay in Mesen, four sampled boss frames and a direct slot replay in RTL, linked ARM plan reconstruction. SPI, menu and interrupted LOAD checked separately. No hardware FPS measurement.'
    return report


def package(arm,core):
    prior=json.loads((REPO/'analysis/nes-boards1320.json').read_bytes())
    report=verify(arm,core)
    target=set(prior['installed_images'])
    package_pair(arm,core,report,work=OUT,source=PRIOR,archives=prior['archives'],
                 retired=set(),target=target,filename=NAME,expected_count=61)
    for mode,entry in report['archives'].items():
        archive=OUT/'handoff'/entry['zip']
        assert sha(archive.read_bytes())==entry['sha256']
        with ZipFile(archive) as z:
            manifest=json.loads(z.read('manifest.json'))
            hashes=manifest['files']
            assert manifest['edition']==1321 and manifest['profile']==mode
            assert len(z.namelist())==len(hashes)+2 and not any('RESTORE' in k.upper() for k in z.namelist())
    for key,(name,_) in GAMES.items():
        args=dict(raw=rom(key).read_bytes(),image=IMAGE)
        board=CARTS[name][0]
        for tree in (set(hashes),set(hashes)|RETIRED):
            assert run(board,arm,1,installed=tree,**args)['menu_released']
        assert run(board,arm,1,installed=(set(hashes)|RETIRED)-{NAME},**args)['rejected_before_start']
    report['installation']=dict(archives_verified=2,release_mock_clean=len(GAMES),
                                release_mock_overlay=len(GAMES),missing_rejected_before_start=len(GAMES))
    (REPO/'analysis/nes-boards1321.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    print(report['archives'])


if __name__=='__main__':
    arm,core=[OUT/s for s in sys.argv[1:3]]
    for action in sys.argv[3:] or ['setup','package']:
        {'setup':setup,'package':package}[action](arm,core)
