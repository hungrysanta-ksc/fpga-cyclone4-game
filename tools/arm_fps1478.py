# SPDX-License-Identifier: MIT
"""Apply shared map priming and target-aware OBJ replacement to both ARM builds."""
from rtl_fps1476 import OUT as BASE
OUT=BASE.parent/'nes-window1478'
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review
from changes_fps1478 import apply


def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'release1476'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1476','1478',c))
        apply(src,trial)
        if mode=='debug' and trial.startswith('final'):
            import diag_fps1478
            diag_fps1478.apply(src)
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'release1476/selectors.json',root/'selectors.json')


if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
