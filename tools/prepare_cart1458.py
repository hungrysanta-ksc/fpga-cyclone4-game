# SPDX-License-Identifier: MIT
"""Apply the save namespace change to both 1457 ARM links."""
from shutil import copytree
from boards1458 import ARM, PREV, MODES, OUT
from prepare_boards1311 import edit
import saves1458


def prepare(mode):
    dst=ARM/mode/'link'
    copytree(PREV/'candidate'/mode/'link',dst,dirs_exist_ok=True)
    src=dst/'src'
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1457','1458',n))
    saves1458.apply(src,mode)
    for f in src.glob('nes_*.c'):
        f.touch()


if __name__=='__main__':
    for mode in MODES:
        prepare(mode)
