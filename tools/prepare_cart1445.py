# SPDX-License-Identifier: MIT
"""1445. Route fixed board geometries, without a title or checksum whitelist."""
import shutil
from prepare_fps1444 import ARM as BASE,OUT as PRIOR,MODES,IDS,edit
from play_cart1445 import OUT,rom
ARM=OUT/'trial'
GAMES={'gim':(0xc5,'gim',2658),'jbr':(0xc6,'jbr',2785),'lag':(0xc7,'lag',2785)}
RULES=""" /* 5B and ExROM legacy headers, VRC7 A4 in NES 2.0. Preserve
  * the existing mapper variants, including other RAM layouts. */
 if(c->format==NES_INES && !c->diskdude && !c->work_ram){
  if(c->mapper==69 && c->wiring==1 && c->prg_size==262144 && c->chr_size==131072)return 0xc5;
  if(c->mapper==5 && c->wiring==2 && c->prg_size==524288 && c->chr_size==262144)return 0xc6;
 }
 if(c->format==NES_20 && c->mapper==85 && c->submapper==2 && c->wiring==2 &&
    c->prg_size==524288 && !c->chr_size && c->work_ram==0x70 && c->pattern_ram==7)return 0xc7;
"""
def prepare():
    for mode in MODES:
        dst=ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst,dirs_exist_ok=True)
        s=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(s/name,('1444','1445',n))
        anchor=' if(c->format==NES_20 && !c->submapper) {\n  static const struct exact_cart'
        edit(s/'nes_cartridge_header.h',(anchor,RULES+anchor))
        edit(s/'nes_menu_diagnostic.c',(r'v73\000";',r'v73\000gim\000jbr\000lag\000";'),
             ('path_offset[73]','path_offset[76]'),('158,158,161};','158,158,161,165,169,173};'),
             ('index>=73','index>=sizeof path_offset'))
        edit(s/'nes_mmc479.h',('return index<73;', 'return index<76;'))
        edit(s/'nes_h1_stm32.c',('0,4,1,1,5};','0,4,1,1,5,1,0,4};'))
        edit(s/'nes_run136.inc',('0xe9,0xe9,0xc4 };','0xe9,0xe9,0xc4,0xc5,0xc6,0xc7 };'))
        edit(s/'nes_savefile.c',('nes_board_id==0xb5 || nes_board_id==0x9c','(nes_board_id&0xfe)==0xc6 || nes_board_id==0xb5 || nes_board_id==0x9c'))
        # JBR exports 2236 (wide maps), LAG waits for the external SRAM
        # clear before it can reply. Its CHR copy supports 2235 receipts.
        edit(s/'nes_native165.c',('bool wide=nes_board_id==0xbc','bool wide=nes_board_id==0xc6 || nes_board_id==0xbc'),
             ('nes_board_id!=0xc1))))','nes_board_id!=0xc1 && nes_board_id!=0xc7))))'))
        edit(s/'nes_checkpoint_gpio.inc',('if((nes_board_id==0xbe','if((nes_board_id==0xc7 || nes_board_id==0xbe'))
        edit(s/'nes_resident211.h',('nes_board_id==0xb7 ||','nes_board_id==0xb7 || nes_board_id==0xc6 ||'))
        edit(s/'nes_planner211.c',('0x7c)<73u','0x7c)<76u'),
             ('nes_board_id!=0xb7 &&','nes_board_id!=0xb7 && nes_board_id!=0xc6 &&'))
        for f in s.glob('nes_*.c'): f.touch()
if __name__=='__main__':prepare()
