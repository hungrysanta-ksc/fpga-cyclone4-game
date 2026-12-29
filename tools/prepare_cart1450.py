# SPDX-License-Identifier: MIT
"""Keep 1448 queue/receipt ordering; don't upload a fully clipped BG edge."""
import shutil
from prepare_boards1311 import edit
from prepare_cart1449 import ARM as PREV, BASE, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1450'
ARM=OUT/'trial'


def diagnostics(src):
    for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
        edit(src/name,('1448','1450',n))
    # DQ4's optional DM61 overlay and ordinary ACK statistics share ptrcache.
    # The saved-slot flag, not the shared MMC5 profile, owns the overlay.
    edit(src/'nes_frame900.h',('#define NES_FRAME900_H','#define NES_FRAME900_H\nextern unsigned char movement_slot;'))
    edit(src/'nes_budget210.c',('static uint8_t movement_slot;','uint8_t movement_slot;'))
    for name,n in [('nes_runtime_board165.inc',1),('nes_plan_service200.c',1),('nes_native_runtime165.c',7)]:
        edit(src/name,('nes_board_id!=0x84','!movement_slot',n))
    edit(src/'nes_native_runtime165.c',
         ('s->frames>1 && now-prev>5040000u',
          'last1374>=5600u+32u*ptrcache[1861] && now-prev>3780000u'))


def clip(src):
    edit(src/'nes_planner211.c',
         (' unsigned prior1391=32;', ''' /* Every normal row passed the PPUMASK agreement check. On a
  * clipped screen, cell 0 spans at most x=0..7 even with fine X.
  * Do not change its map word. Keep its slot pinned and process all 32
  * later cells normally, including the exposed right edge. A new coarse
  * origin or an unmasked screen compares the actual retained word. */
 const bool clip1450=regular1433 && !wave && p->display_mask==0x18;
 unsigned prior1391=32;'''),
         ('if(width1306==32 && !p->hofs[first[g]]','if(!clip1450 && width1306==32 && !p->hofs[first[g]]'),
         ('warm1391(p,((c/32)','if(i || !clip1450)warm1391(p,((c/32)'),
         ('warm1391(p,a*2,','if(x || !clip1450)warm1391(p,a*2,'),
         ('map_word185(p,at,slot|','if(x || !clip1450)map_word185(p,at,slot|'))


def prepare(mode):
    link=ARM/mode/'link'
    shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':diagnostics(src)
    clip(src)
    for path in src.glob('nes_*.c'):path.touch()


if __name__=='__main__':
    for mode in MODES:prepare(mode)
