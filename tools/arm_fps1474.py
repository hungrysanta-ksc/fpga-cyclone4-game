# SPDX-License-Identifier: MIT
"""Keep 1473 release behavior and log capture generations in the 60 s debug build."""
from board_fps1474 import BASE,OUT
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review
from diag_fps1474 import apply


def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'trial'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1473','1474',c))
            apply(src)
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'trial/selectors.json',root/'selectors.json')


if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
