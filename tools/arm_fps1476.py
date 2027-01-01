# SPDX-License-Identifier: MIT
"""Apply shared row alignment and OBJ changes to both ARM builds."""
from board_fps1475 import OUT as BASE
OUT=BASE.parent/'nes-window1476'
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review
from changes_fps1476 import apply


def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'final'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1475','1476',c))
        apply(src,trial)
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'final/selectors.json',root/'selectors.json')


if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
