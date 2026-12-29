# SPDX-License-Identifier: MIT
"""JBK town transport and shared split-scroll protection on the 1451 link."""
import shutil
from prepare_boards1311 import edit
from prepare_cart1451 import ARM as BASE, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1452'
ARM=OUT/'column'

def prepare(mode,root=ARM,columns=True):
    link=root/mode/'link'
    shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':
        for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/name,('1451','1452',n))
    edit(src/'nes_resident211.h',('nes_board_id==0xc6 ||','nes_board_id==0xc6 || nes_board_id==0xc8 ||'))
    edit(src/'nes_native165_bulk.inc',
        ('The LAG, M5U,','The JBR, JBK, LAG, M5U,'),
        ('bool host=(nes_board_id==0xc7 ||','bool host=((unsigned)(nes_board_id-0xc6)<3u ||'))
    # Skip invalidation only for physical ROM tiles. All selectors are
    # checked against the actual bitstreams in survey_cart1452.py.
    edit(src/'nes_resident211.c',('page!=0 : nes_board_id==0xbd',
           'page!=0 : nes_board_id==0x87 ? page!=0x20 : nes_board_id==0x8e ? page!=0x3b : nes_board_id==0xbd'))
    edit(src/'nes_planner211.c',
         (' bool regular1433=',""" /* An IRQ can switch CHR between the two pattern planes of just
  * one cell. Keep the same ring as the neighbouring ordinary frames.
  * Exclude column zero (fine Y anchor) and the optional 33rd cell.
  * Only placement is shared. The full exceptional builder still owns
  * the cell and its two physical tags, with no direct row reuse. */
 unsigned seam1452=224;
 if(s->counts[3]==1 && !s->patch_count && !backdrop_used && !compact1158 && !wave){
  unsigned pos=(s->exceptions[0]>>6)&8191, y=pos/33;
  if(pos%33 && pos%33<32 && y && y<223 &&
     (s->rows[y]>>3)!=(s->rows[y-1]>>3) &&
     (s->rows[y]>>3)!=(s->rows[y+1]>>3))seam1452=y;
 }
 bool regular1433="""),
         ('!compact1158 && !s->counts[3] && !s->patch_count && !backdrop_used && !solid1411;',
          '!compact1158 && (!s->counts[3] || seam1452<224) && !s->patch_count && !backdrop_used && !solid1411;'),
         ('!fixed1444 && !wave && !compact1158 && !s->counts[3] && !backdrop_used &&',
          '!fixed1444 && !wave && !compact1158 && (!s->counts[3] || seam1452<224) && !backdrop_used &&'),
         (' unsigned origin){',' unsigned origin,unsigned seam1452){'),
         ('   if(patched(s,z) ||','   if(y==seam1452 || z==seam1452 || patched(s,z) ||'),
         ('panes1446(s,p,first,end,bank,origin);','panes1446(s,p,first,end,bank,origin,seam1452);'))
    if columns:
        # Keep the old admission test for changed columns and acknowledged
        # banks. A fractional X exposes column 32 even on the first shake.
        edit(src/'nes_planner211.c',
             ('extern void nes_turn1436(const struct nes_native_video165 *,bool);',
              'extern void nes_turn1436(const struct nes_native_video165 *,bool,bool);'),
             ('nes_turn1436(p,regular1433);','nes_turn1436(p,regular1433,seam1452<224);'))
        edit(src/'nes_native_sink165.c',
             ('nes_turn1436(const struct nes_native_video165 *p,bool regular){',
              'nes_turn1436(const struct nes_native_video165 *p,bool regular,bool seam){'),
             ('h->offer=h->pair || (h->recent_y && dx);',
              'h->offer=h->pair || (h->recent_y && dx) || (seam && (p->hofs[0]&7));'))
    for f in src.glob('nes_*.c'):f.touch()

if __name__=='__main__':
    for mode in MODES:prepare(mode)
