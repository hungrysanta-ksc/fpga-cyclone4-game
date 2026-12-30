# SPDX-License-Identifier: MIT
"""Run the linked ARM selector, runtime SPI driver, menu and save checks."""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zlib import crc32
import sys

from check_fps1414 import SIZES, probe
from check_boards1312 import select, debug_first_data
from check_cart_state1059 import state
from check_nes_retail_return1054 import run
from play_boards1338 import rom
from prepare_fps1431 import ARM, BASE, RTL, NAME, IDS, MODES, OUT, TREE
from slots_fps1431 import ROM_NAME, ROM_CRC

IMAGE='/sd2snes/'+NAME


def clocks(mode):
    result={}
    for board in (*IDS,0x83,0x85,0xb4,0xb6,0x81,0xa4,0xa7,0x95):
        rates={}
        for op,n in SIZES.items():
            values=[]
            for root in (BASE,ARM):
                hz=probe(root/mode/'link/src/obj-nes-100/sd2snes.elf',op,n,board)[-1]
                fast=board in (0x81,0xa4,0xa7,0x95) or (board in IDS and root==ARM)
                assert hz==(5250000 if fast and op not in (0xeb,0x70,0x73) else 2625000),(board,op,hz)
                values.append(hz)
            rates[f'{op:02x}']=values
        result[f'{board:02x}']=rates
    return result


def route(key):
    raw=((Path.home()/'Downloads/test'/ROM_NAME) if key=='dqk' else rom('dq3')).read_bytes()
    chip=IDS[key!='dqk']
    if key=='dqk':assert crc32(raw)==ROM_CRC
    return chip,raw


def check(key):
    if key in MODES:
        row=clocks(key)
    else:
        chip,raw=route(key)
        for mode in MODES:
            select(ARM,mode,raw,chip,IMAGE)
        assert debug_first_data(ARM,raw,chip,IMAGE)[-1]==0x61
        opt=dict(raw=raw,image=IMAGE)
        menu=run(chip,ARM,1,**opt)
        assert menu['menu_released'] and not menu['sd_writes']
        assert run(chip,ARM,1,**opt,wrong_mu_id='initial')['rejected_before_start']
        assert run(chip,ARM,1,**opt,wrong_mu_id='bound')['held_reset']
        row=dict(board=chip,crc32=f'{crc32(raw):08x}',first_data=True,menu=True,wrong_id_rejected=True)
    (ARM/(key+'.json')).write_bytes(json.dumps(row,indent=2).encode())
    print('PASS',key,flush=True)


def interchange(key):
    chip,raw=route(key)
    payload=(RTL/(key+'-gameplay.bin')).read_bytes()
    assert len(payload)==22280 and raw[6]&2
    for mode in MODES:
        for before,after in ((BASE,ARM),(ARM,BASE)):
            assert state(chip,crc32(raw),len(raw)-16,len(payload),before,8192,mode,has_battery=True,
                         gameplay=payload,restore_root=after,check_lengths=True)==payload
    print('PASS',key,'1430/1431 slots both ways',flush=True)
    return key


if __name__=='__main__':
    if 'image' in sys.argv:
        import image_cart1413 as pkg
        from unittest.mock import patch
        with patch.object(pkg,'OUT',OUT),patch.dict(pkg.TRIALS,{TREE:RTL.name}):
            pkg.image(TREE,RTL.name,arm=ARM)
        sys.exit()
    with ProcessPoolExecutor(3) as pool:
        if 'slots' in sys.argv:
            keys=list(pool.map(interchange,['dqk','dq337']))
            (ARM/'interchange.json').write_bytes(json.dumps(keys).encode())
        else:list(pool.map(check,sys.argv[1:] or ['debug','release','dqk','dq337']))
