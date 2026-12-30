# SPDX-License-Identifier: MIT
"""MMC5 EXRAM with large pattern RAM, 32 KiB battery image and expansion audio."""
from pathlib import Path
import shutil
from prepare_boards1311 import edit
from prepare_cart1450 import ARM as BASE, OUT as PRIOR, MODES, GAMES as OLD, rom as previous

OUT=PRIOR.parent/'nes-window1451'
ARM=OUT/'beta'
GAMES={**OLD,'jbk':(0xc8,'jbk',37601)}

def rom(key):
    if key=='jbk':return Path.home()/'Downloads/nes9/Just Breed v1.6 (K).nes'
    return previous(key)

def prepare(mode):
    link=ARM/mode/'link'
    shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1450','1451',n))
    edit(src/'nes_cartridge_header.h',('{5,2,0x70,12,8,0,0xb8}', '{5,2,0x90,12,8,0,0xc8},{5,2,0x70,12,8,0,0xb8}'))
    edit(src/'nes_menu_diagnostic.c',(r'lag\000";',r'lag\000jbk\000";'),
         ('path_offset[76]','path_offset[77]'),('165,169,173};','165,169,173,177};'))
    edit(src/'nes_mmc479.h',('return index<76;','return index<77;'))
    edit(src/'nes_h1_stm32.c',('1,1,5,1,0,4};','1,1,5,1,0,4,4};'))
    edit(src/'nes_run136.inc',('0xc5,0xc6,0xc7 };','0xc5,0xc6,0xc7,0xca };'))
    edit(src/'nes_checkpoint_gpio.inc',('if((nes_board_id==0xc7','if((nes_board_id==0xc8 || nes_board_id==0xc7'))
    edit(src/'nes_savefile.c',('unsigned nes_state_size(uint32_t bytes){',
         'unsigned nes_state_size(uint32_t bytes){\n    if(nes_board_id==0xc8)return 37601u*8;'))
    edit(src/'nes_savefile.h',('|| nes_board_id==0xc1) ? 32768u','|| nes_board_id==0xc1 || nes_board_id==0xc8) ? 32768u'))
    edit(src/'nes_planner211.c',('0x7c)<76u','0x7c)<77u'),
         ('nes_board_id!=0xc6 &&','nes_board_id!=0xc6 && nes_board_id!=0xc8 &&'))
    # A split can occupy one exceptional line. Reinforce a persistent
    # change on its second line, preserving the exact per-line offsets.
    edit(src/'nes_planner211.c',('if(anchored1446 && y && n>y+1 &&',
         '''if((anchored1446 || ((nes_board_id==0x84 || nes_board_id==0xb5) &&
      s->counts[3]==1 && !s->patch_count)) && y && n>y+1 &&'''))
    edit(src/'nes_plan_service200.c',('if(nes_board_id==0xc6 &&',
         'if((nes_board_id==0xc6 || nes_board_id==0xc8) &&',2))
    for path in src.glob('nes_*.c'):path.touch()

if __name__=='__main__':
    for mode in MODES:prepare(mode)
