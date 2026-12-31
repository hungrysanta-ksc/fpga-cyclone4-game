# SPDX-License-Identifier: MIT
"""Apply the same source-line and exception tests to all logical routes."""
from board_fps1473 import BASE,OUT
from prepare_boards1311 import edit
from shutil import copytree,copyfile
from unittest.mock import patch
import sys,check_review1468 as review


def exceptions(p):
    edit(p,('uint32_t special_maps=0;', 'uint32_t special_maps=0,bands1473=0;'),
         ('unsigned pos=(v>>6)&8191;', '''unsigned pos=(v>>6)&8191;
  bands1473|=1u<<((pos/33)>>3);'''),
         ('uint64_t exceptional=0;', '''uint64_t exceptional=0;
  /* Reject only disjoint bands. Still match exact scanline and column
   * in a nonempty band, including column 32. */
  if(bands1473 && (bands1473>>(first[g]>>3))&
     ((2u<<(((end[g]-1)>>3)-(first[g]>>3)))-1u))'''),
         ('unsigned dest=g==bridge1455?y-first[g]:fine(s,p->oam,y,0,false);mapping[dest*2]=(uint8_t)fine(s,p->oam,y,x,true);mapping[dest*2+1]=(uint8_t)fine(s,p->oam,y,x,false);',
          '''/* On consecutive groups vofs already encodes column-zero fine Y.
    * Page shifts and band placement only add multiples of eight.
    * For special layouts keep the original destination lookup. */
   unsigned dest=g==bridge1455?y-first[g]:
     (bridge1455!=32 || compact1158 || fixed1444)?fine(s,p->oam,y,0,false):
     ((p->vofs[y]+y+1)&7);
   unsigned n=find1472(s,p->oam,33*y+x);
   unsigned bits=n?s->exceptions[n-1]:9u*(s->rows[y]&7);
   mapping[dest*2]=bits&7;mapping[dest*2+1]=(bits>>3)&7;'''))


def blank(p):
    edit(p,('unsigned raw_count=0;bool backdrop_used=false;', 'unsigned raw_count=0,flat1473=0;bool backdrop_used=false;'),
         ('slots[raw_count-1]=different!=0;', '''slots[raw_count-1]=different!=0;
   if(!different)flat1473|=1u<<(raw_count-1);'''),
         ('  memset(order,0,128);', '''  memset(order,0,128);
  /* No previous map offer here. Only reserve the unused left row
   * when exact composed backdrop matches bring a full raw transfer
   * into the two-line format. Retain the source's OBJ exclusions. */
  if(groups<32 && raw_count>2 && raw_count-__builtin_popcount(flat1473)<=2){
   for(unsigned x=0;x<32;x++)map_word185(p,2*(31*32+x),0);
   p->patch_count=0;
   for(unsigned i=0;i<raw_count;i++){
    unsigned y=lines[i];
    if(flat1473&(1u<<i)){
     slots[i]=255;p->vofs[y]=247-(y&~7u);
    }else{
     lines[p->patch_count]=y;slots[i]=p->patch_count++;
     p->vofs[y]=(slots[i]-y-1)&1023;
    }
   }
   lines[p->patch_count]=224;
  }'''))


def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'final'/mode/'link',src.parent)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1472','1473',c))
        p=src/'nes_planner211.c'
        exceptions(p)
        blank(p)
        for f in src.glob('nes_*.c'):f.touch()
    copyfile(BASE/'final/selectors.json',root/'selectors.json')


if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
