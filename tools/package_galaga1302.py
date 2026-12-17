# SPDX-License-Identifier: MIT
"""NROM profiling pair. Preserve every board image from the 1301 SD roots."""
import json
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from stage_nes_slots1302 import ROOT,LINK,previous
from test_galaga1302 import GAMES,CARTS,rom,scene
from report_galaga1302 import physical,reference
from run_nes_joint1277 import probe
from check_cart1102 import linked,menu,reload
from package_nes_slots1300 import passed,read,digest,REPO,export,retail,decode

def arm_tests():
    linked(OUT=LINK,GAMES=GAMES,CARTS=CARTS,rom=rom)
    with patch.object(retail,'OUT',LINK):
        retail.long_run()
        retail.reset_exit(direct_gpio=True)
    menu(ROOT/'board1126',CARTS,settle=True,client_root=ROOT.parent)

def driver():
    checks={}
    for mode in ('release','debug'):
        elf=LINK/mode/'link/src/obj-nes-100/sd2snes.elf'
        for board,hz in ((0xa7,2625000),(0x95,5250000)):
            for op,n in ((0xd0,8),(0xd1,131),(0xd2,8),(0xd3,8),(0xe0,20),(0xe1,259),(0xe8,20),(0xe9,105),(0xea,7)):
                assert probe(elf,op,n,board)[-1]==hz
            checks[f'{mode}-{board:02x}']=hz
    return checks

def main():
    board=ROOT/'board1126'
    src=ROOT.parent/'nes-cart1126/config-nr0'
    for f in (src/'inputs').rglob('*'):
        if f.is_file():
            used=(board/'nr0'/f.relative_to(src/'inputs')).read_bytes()
            if f.name=='board.sdc':
                # The earlier simulation snapshot predates these placement constraints.
                assert f.read_bytes().startswith(used)
                assert all(line.startswith('set_max_delay ') for line in f.read_bytes()[len(used):].decode().strip().splitlines())
            else:
                assert f.read_bytes()==used
    trace=passed('galaga','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',board)
    assert sum('visible pixels=61440' in x for x in trace)==3
    passed('checkpoint','PASS cart SPI 2658 words each way',board)
    display=passed('replay-1302-galaga','PASS replay',board)
    # Negative fixture. A correct checkpoint is not proof of display admission.
    capture=next(line[2:] for line in (board/'replay-1302-galaga-vsim.log').read_text().splitlines()
                 if line.startswith('# CAPTURE '))
    assert 'owned=1 valid=0 errors=0002000' in capture and 'objects=128' in capture
    obj=passed('obj','PASS fixed OAM replay frames=3600 overflow=1012',board)
    assert reference(ROOT)['all']['estimated_over_128']==1012
    arm_tests()
    saved=(board/'galaga-gameplay.bin').read_bytes()
    assert len(saved)==21264 and saved!=scene('galaga')
    fw,links,restored={},{},{}
    old=read(REPO/'analysis/nes-window1301.json')
    nr=read(REPO/'analysis/nes-cart1126.json')['boards']['nr0']
    for mode in ('release','debug'):
        path=previous.ROOT/'handoff'/old['archives'][mode]['zip']
        assert digest(path.read_bytes())==old['archives'][mode]['sha256']
        with ZipFile(path) as z:
            baseline=z.read('sd2snes/firmware.stm')
            m4b=z.read('sd2snes/nes-m4b.bi3')
            image=z.read('sd2snes/nes-nr0.bi3')
            assert digest(image)==nr['board_sha256']
            assert decode(image)==(src/'board.rbf').read_bytes()
        data=(LINK/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        assert len(data)==len(baseline)<=212992
        changed=[(x,y) for x,y in zip(baseline[512:],data[512:]) if x!=y]
        if mode=='release':
            assert not changed
        else:
            assert sorted(changed)==sorted([(149,167)]+[(49,50)]*5+[(21,22)]*2)
        fw[mode]=digest(data)
        links[mode]=dict(sha256=fw[mode],flash=len(data),payload_changes=len(changed))
        restored[mode]=reload('galaga',mode,saved,OUT=LINK,GAMES=GAMES,CARTS=CARTS,rom=rom)
    game=dict(game='galaga',rom_crc32='0602f982',scene='Stage 1 NMI 985',saved_bytes=len(saved),
              saved_sha256=digest(saved),firmware=fw,reloaded=restored,trace=trace,
              cold_load=True,continued=True,compared_pixels=61440,cpu_fetches=64)
    report=dict(edition=1302,baseline=1301,archives={},links=links,gameplay_roundtrips=[game],
                arm=read(LINK/'arm.json'),replay=display,collector_rejection=capture,isolated_oam=obj,board_sha256=nr['board_sha256'],
                spi_hz=driver(),hardware_1301=physical(Path.home()/'Downloads'),
                reference_3600=reference(ROOT),scope='No-input Mesen video changes, separate RTL Stage 1 checkpoint, ARM FAT and menu. No hardware measurement of 1302.')
    export(m4b,report,ROOT,LINK)
    for mode in ('release','debug'):
        with ZipFile(ROOT/'handoff'/report['archives'][mode]['zip']) as z, ZipFile(previous.ROOT/'handoff'/old['archives'][mode]['zip']) as prior:
            assert {n for n in z.namelist() if n.startswith('sd2snes/') and z.read(n)!=prior.read(n)}=={'sd2snes/firmware.stm'}

if __name__=='__main__':
    main()
