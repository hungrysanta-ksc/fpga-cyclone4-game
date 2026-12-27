# SPDX-License-Identifier: MIT
"""Check linked code, the AXD geometry matrix and real gameplay slot bytes."""
import json,sys
from concurrent.futures import ProcessPoolExecutor
from zlib import crc32
from prepare_fps1414 import BASE,ARM,AXD_IDS,OLD,OUT,NAME
from play_boards1344 import GAMES,CARTS,SCENES,rom
from check_cart_state1059 import state
from check_boards1312 import select,debug_first_data
from check_nes_retail_return1054 import run
from run_nes_joint1277 import probe
from check_cart1413 import headers,recent
from arm_cart1413 import GAMES as EXTRA
import check_fps1408 as prior
from play_cart1413 import rom as additional_rom
from unittest.mock import patch

SIZES={208:8,209:255,210:8,211:8,224:20,225:259,232:20,233:105,234:7,235:7,112:8,115:8}
OLD_FAST=(0x95,0xa7,0x88,0x9f,0xa0)
def speeds(mode):
    rates={}
    assert set(AXD_IDS)=={p[0] for p in CARTS.values()}
    for board in (*AXD_IDS,*OLD_FAST,0x94,0xc0):
        speeds=[]
        for op,n in SIZES.items():
            fast=board in AXD_IDS+OLD_FAST and op not in (235,112,115)
            hz=probe(ARM/mode/'link/src/obj-nes-100/sd2snes.elf',op,n,board)[-1]
            assert hz==(5250000 if fast else 2625000),(mode,board,op,hz)
            speeds.append(hz)
        rates[f'{board:02x}']=speeds
    for op,n in SIZES.items():
        assert probe(BASE/mode/'link/src/obj-nes-100/sd2snes.elf',op,n,0xa4)[-1]==2625000
    return dict(ops=[f'{op:02x}' for op in SIZES],hz=rates)

def game(key):
    name,crc=GAMES[key]
    board=CARTS[name][0]
    raw=rom(key).read_bytes()
    assert crc32(raw)==crc
    if key=='contra':
        from pathlib import Path
        assert raw==(Path.home()/'Downloads/frame/Contra (U) [!].nes').read_bytes()
    image='/sd2snes/'+NAME
    for mode in ('debug','release'):
        select(ARM,mode,raw,board,image)
    assert debug_first_data(ARM,raw,board,image)[-1]==0x61
    retail=run(board,ARM,1,raw=raw,image=image)
    assert retail['menu_released'] and not retail['sd_writes']
    scene,=[k for k,v in SCENES.items() if v==key]
    data=(OLD/(scene+'-gameplay.bin')).read_bytes()
    for mode in ('debug','release'):
        assert state(board,crc,len(raw)-16,len(data),BASE,8192,mode,
                     has_battery=bool(raw[6]&2),gameplay=data,restore_root=ARM,check_lengths=True)==data
    return dict(board=board,slot=len(data),both_profiles=True,menu=True)

def check(key):
    if key in ('release','debug'):
        result=speeds(key)
    elif key=='routes':
        for mode in ('release','debug'):headers(ARM,mode)
        recent(ARM)
        with patch.object(prior,'GAMES',EXTRA),patch.object(prior,'rom',additional_rom):
            for k in EXTRA:prior.check(ARM,k)
        result=dict(nes8=7,recent=6)
    else:result=game(key)
    (OUT/('checked-'+key+'.json')).write_text(json.dumps(result))
    print('PASS',key,flush=True)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(check,sys.argv[1:] or ['debug','release','routes',*GAMES]))
