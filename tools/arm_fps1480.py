# SPDX-License-Identifier: MIT
"""Bank-local sprite keys, row placement and shared MMC3 telemetry."""
from board_fps1480 import OUT,BASE,edit,copytree
from shutil import copyfile
from unittest.mock import patch
import check_review1468 as review
import sys

def obj(src):
    # The same OBJ slot can hold two different tags in alternating VRAM
    # banks. Store the other tag in the RUN workspace, never across RESET.
    edit(src/'nes_resident211.h',
         ('uint8_t prev1429,bias1429,prev_x1433,bias_x1433;', '''uint8_t prev1429,bias1429,prev_x1433,bias_x1433;
 uint32_t other_obj[128];'''),('==6032','==6544'))
    edit(src/'nes_resident211.c',
         ('if(s->epoch!=epoch){','''if(s->epoch!=epoch){
  memset(s->other_obj,255,sizeof s->other_obj);'''),
         (' rebuild221(s,content-1);',''' /* Swap only after a committed display. A writable CHR change
  * also invalidates the opposite directory's affected page. */
 for(unsigned j=0;j<s->obj_slots;j++){
  uint32_t old=s->obj[j];
  if(content>1 && old!=UINT32_MAX)invalidate_page(s,1024+j,old,content-1);
  s->obj[j]=s->other_obj[j];s->other_obj[j]=old;
 }
 rebuild221(s,content-1);'''),
         ('  clear(s->resident[0],index);clear(s->resident[1],index);','''  if(kind)clear(s->resident[s->target],index);
  else{clear(s->resident[0],index);clear(s->resident[1],index);}'''))

def stable(src):
    # Only retry an exhausted group table before any map or tile is sent.
    # On wave displays keep continuous runs intact. Only an unshifted
    # re-entry after a break may alias an identical non-exceptional map.
    # Translated scanlines still need their own HDMA and edge cells.
    edit(src/'nes_planner211.c',
         ('if(!wave && !compact1158){\n   unsigned y=first[g];','if(!compact1158){\n   unsigned y=first[g];'),
         ('while(y<end[g] && !(p->hofs[y]&7))y++;',
          'while(y<end[g] && !(p->hofs[y]&7) && !(wave && ((s->raster[y]>>15)&31)))y++;'),
         ('if((nes_board_id!=0x7c && nes_board_id!=0xb7', 'if((!wave && nes_board_id!=0x7c && nes_board_id!=0xb7'),
         ('if(compact1158 && !(special_maps', 'if(compact1158 && (!wave || prior_fine==8) && !((s->raster[y]>>15)&31) && !(special_maps'),
         ('bool solid1411=!wave', '''/* Do not re-anchor every row during a one-frame lull in a
  * translated scroll. 255 cannot be a real previous column (1..64). */
 bool hold1480=!wave && resident->prev_x1433==255 && s->counts[2];
 resident->prev_x1433=wave?255:resident->prev_x1433==255?0:resident->prev_x1433;
 wave|=hold1480;
bool solid1411=!wave'''),
         (' if(regular1433 && wave){\n  for(unsigned i=0;i<224;i++)\n   if((s->raster[i]>>15)&31){regular1433=false;break;}\n }\n', ' if(wave)regular1433=false;\n'))

def prepare(trial):
    root=OUT/trial
    for mode in ['release','debug']:
        src=root/mode/'link/src'
        copytree(BASE/'final'/mode/'link',src.parent)
        edit(src/'nes_cartridge_header.h',('  if(c->mapper==11 &&','''  if(c->mapper==66 && c->wiring==1 && !c->work_ram && c->chr_size==32768)return 0xaf;
  if(c->mapper==11 &&'''))
        edit(src/'nes_mmc479.h',(' if(nes_board_id==0x9c && nes_prg_bytes',''' if(nes_board_id==0xaf && nes_cart_bytes==0x28000u)return 0xd4;
 if(nes_board_id==0x9c && nes_prg_bytes'''))
        edit(src/'nes_savefile.c',('nes_board_id==0x9b || nes_board_id==0xae','nes_board_id==0x9b || (nes_board_id&0xfe)==0xae'))
        if trial!='map':obj(src)
        if trial!='obj':stable(src)
        if mode=='debug':
            for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/n,('1479','1480',c))
            edit(src/'nes_runtime_board165.inc',('if(nes_board_id!=0xa2){memcpy(buf+392','if(!trace1480()){memcpy(buf+392'))
            edit(src/'nes_mmc479.h',('#define NES_MMC479_BOARD_ID', '''static inline int trace1480(void){
 return nes_board_id==0xa2 || nes_board_id==0x98 || nes_board_id==0x7c;
}
#define NES_MMC479_BOARD_ID'''))
            run=src/'nes_native_runtime165.c'
            text=run.read_text()
            # The frame-start bin saturates at 11 in nes_budget210_frame.
            edit(run,('nes_board_id==0xa2 && !movement_slot','trace1480() && !movement_slot'),
                 ('bool capture1474=nes_board_id==0xa2;', 'bool capture1474=trace1480();'),
                 (text[text.index('   /* Debug only. Keep the first long interval'):text.index('   uint32_t *peak=ptrcache')],'   /* Preserve one maximum per five-second bin. */\n   unsigned slot=nes_budget210.bin;\n'),('slot<12 && ','',2))
            edit(src/'nes_budget210.c',('b[B210_PLANS]++;','if(q->kind==1)b[B210_REUSE_PLAN]++;b[B210_PLANS]++;'))
        for p in src.glob('nes_*.c'):p.touch()
    copyfile(BASE/'final/selectors.json',root/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==2:prepare(sys.argv[1])
    else:
        with patch.object(review,'OUT',OUT):review.check(*sys.argv[1:])
