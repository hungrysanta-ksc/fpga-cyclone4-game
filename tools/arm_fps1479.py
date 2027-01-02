# SPDX-License-Identifier: MIT
"""Decode verified MMC3 raster translations to both ARM builds."""
from arm_fps1478 import OUT as BASE
OUT=BASE.parent/'nes-window1479'
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review



def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'final'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1478','1479',c))
        # V47 translates these bits already. Only opt in for an actual
        # displacement in the paired MMC3 images. Other selectors sharing
        # MN4 also need decoding when such a row occurs.
        edit(src/'nes_planner211.c',
             ('if(nes_board_id==0xb4)for(unsigned i=0;i<224;i++)',
              'if(nes_board_id==0xb4 || nes_board_id==0x7c || nes_board_id==0x89 || nes_board_id==0x8b || (unsigned)(nes_board_id-0x96)<=3 || nes_board_id==0x9e || nes_board_id==0xa7)for(unsigned i=0;i<224;i++)'))
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'final/selectors.json',root/'selectors.json')


if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
