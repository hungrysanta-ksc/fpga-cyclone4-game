# SPDX-License-Identifier: MIT
"""Verify the 1426 marker, linked ARM recovery path and existing SD slot format."""
from unittest.mock import patch
from pathlib import Path
import json
from zlib import crc32
from zipfile import ZipFile

from arm_cart1424 import GAMES
from arm_cart1426 import ARM, BASE
from arm_cart1425 import OUT, PREV
from package_cart1424 import SCENES, BEGIN
from play_cart1424 import rom
from check_cart_state1059 import state
import check_fps1408 as linked

AFFECTED = tuple(GAMES)
FIRMWARE = 'link/src/obj-nes-100/firmware.stm'


def check():
    for mode in ('debug', 'release'):
        fw = (ARM/mode/FIRMWARE).read_bytes()
        with ZipFile(OUT/'handoff'/f'NES-1425-{mode.upper()}-SD-ROOT.zip') as z:
            old = z.read('sd2snes/firmware.stm')
        assert (BASE/mode/FIRMWARE).read_bytes() == old
        assert len(fw)<=212992
        assert old != fw
        if mode == 'debug':
            assert b'debug1426' in fw and b'DEBUG1426' in fw
            assert b'debug1425' not in fw and b'DEBUG1425' not in fw
    result = {}
    for key in AFFECTED:
        with patch.multiple(linked, GAMES=GAMES, rom=rom):
            linked.check(ARM,key,trace=True)
        route = json.loads((ARM/f'{key}-check.json').read_bytes())
        assert route['retail']['menu_released'] and not route['retail']['sd_writes']
        raw = rom(key).read_bytes()
        chip, image, words = GAMES[key]
        slot = (PREV/(SCENES[key]+'-gameplay.bin')).read_bytes()
        battery = bool(raw[6]&2)
        for fast, mode in enumerate(('debug', 'release')):
            data = (ARM/f'{key}-{mode}.spi').read_bytes()
            assert next(data[i+4] for i in range(0,len(data),8) if data[i]==0x60)==BEGIN[key]+fast
            assert len(slot) == words*8
            restored = state(chip,crc32(raw),len(raw)-16,len(slot),root=ARM,mode=mode,
                             battery_bytes=8192,has_battery=battery,header_battery=battery,
                             check_lengths=True,gameplay=slot)
            assert restored == slot
        result[key] = dict(image=image, profile=chip, begin=BEGIN[key], battery=battery,
                           old_slot=len(slot), debug_and_release=True, return_to_menu=True)
        print('PASS SD',key,len(slot),flush=True)
    (ARM/'verified.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    check()
