# SPDX-License-Identifier: MIT
"""LAG only. Return CHR after checked END. Limit fast SPI to bulk commands."""
from pathlib import Path
import shutil
from prepare_fps1414 import split_snapshot
from prepare_boards1311 import edit
from prepare_cart1446 import OUT as BASE

OUT=BASE.parent/'nes-window1447'
SOURCE=BASE/'lag/fit/inputs'
DEST=OUT/'lag/lag'
WORK=OUT/'lagwork'

def board():
    shutil.copytree(SOURCE,DEST,dirs_exist_ok=True)
    split_snapshot(DEST)
    snap=DEST/'nes_chr_snapshot.sv'
    assert 'if(held && retire && retire_gen==owner && !discard)' in snap.read_text()
    edit(snap,('discard || (retire && retire_gen==owner)',
               'discard || (held && retire && retire_gen==owner)'))

def arm(src):
    edit(src/'nes_native165_bulk.inc',
         ('The M5U, CS1, AXD, M4B, MXR and NROM', 'The LAG, M5U, CS1, AXD, M4B, MXR and NROM'),
         ('bool host=(nes_board_id==0x84', 'bool host=(nes_board_id==0xc7 || nes_board_id==0x84'))
if __name__=='__main__':board()
