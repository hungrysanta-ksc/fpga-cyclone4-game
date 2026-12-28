# SPDX-License-Identifier: MIT
"""Share adjacent identical BG maps across fine-Y wrap on COOL."""
import shutil
from prepare_fps1438 import ARM as BASE, OUT as PRIOR, MODES, IDS, edit

OUT=PRIOR.parent/'nes-window1439'
ARM=OUT/'trial'


def prepare():
    dst=ARM/'cool'
    shutil.copytree(BASE/'cool',dst)
    # The scratch comparison includes all 33 physical tags and attributes.
    # Preserve discontinuities and invalid predecessors. Fine Y is still
    # carried in the per-line descriptor including the 7 -> 0 wrap.
    edit(dst/'nes_native_compact181.sv',
         (" || row_fine==0 || row_fine!=last_fine+3'd1", " || row_fine!=last_fine+3'd1"))
    for mode in MODES:
        link=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',link)
        src=link/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1438','1439',n))
        # Reuse only identity rows with matching map, palette and coarse X.
        # Existing special_maps guards include exceptions on later lines.
        edit(src/'nes_planner211.c',
             ('if(((nes_board_id>=0xaa && nes_board_id<=0xac)',
              'if((nes_board_id==0xbf || (nes_board_id>=0xaa && nes_board_id<=0xac)'))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    prepare()
