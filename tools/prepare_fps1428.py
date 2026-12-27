# SPDX-License-Identifier: MIT
"""Bind the existing cold boot handshake to the CS1 consumer only."""
import shutil
import sys

from prepare_fps1404 import program
from prepare_fps1427 import PROBES, REPO, FINAL as OLD, OUT as PRIOR, TREE, IMAGE, IDS, edit

OUT = PROBES/'nes-window1428'
BASE = PRIOR/'scroll'
ARM = OUT/'locked'
RTL = OUT/'center'
# Release near line 76. Keep the 550 iteration guard after the marker.
TICKS = 2800
MODES = ('debug', 'release')


def arm():
    for mode in MODES:
        dst = ARM/mode/'link'
        shutil.copytree(BASE/mode/'link', dst)
        src = dst/'src'
        if mode == 'debug':
            for name, n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                edit(src/name, ('1427','1428',n))
        # Only the physical image determines the startup contract. Neither
        # a restore nor a boot probe may wait for the release marker.
        edit(src/'nes_checkpoint_gpio.inc',
             ('nes_board_id==0x82 || nes_board_id==0x9d',
              '(unsigned)(nes_board_id-0x81)<2u || nes_board_id==0x9d'),
             ('nes_board_id==0xad || nes_board_id==0xb0',
              '(unsigned)(nes_board_id-0xad)<4u || nes_board_id==0x94 || nes_board_id==0x9b'))
        for f in src.glob('nes_*.c'):
            f.touch()


def consumer(ticks):
    src = bytes.fromhex((OLD/TREE/'sink-program.hex').read_text())
    assert src[0xdc:0xe3] == bytes.fromhex('e2 20 a9 e1 8f 00 70')
    return program(src,ticks=ticks,offset=0x1a70)


def board():
    dst = RTL/TREE
    shutil.copytree(OLD/TREE, dst)
    (dst/'sink-program.hex').write_bytes((consumer(TICKS).hex('\n')+'\n').encode())


if __name__ == '__main__':
    for task in sys.argv[1:]:
        {'arm':arm,'board':board}[task]()
