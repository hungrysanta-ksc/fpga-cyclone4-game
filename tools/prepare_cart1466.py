# SPDX-License-Identifier: MIT
"""Verified backdrop bands and bounded spill rows for dense split screens."""
from prepare_cart1465 import OUT as BASE,edit
from pathlib import Path
from shutil import copytree
import sys
OUT=BASE.parent/'nes-window1466'
def board(k):
    b=OUT/k/'board'
    copytree(BASE/k/('compact' if k=='m5u' else 'board'),b,dirs_exist_ok=True)
    # Bit 43 was tied low. Only committed normal lines can carry it.
    edit(b/'nes_native_raster181.sv',("7'd0,bank,3'b0,line_mask[4]", "7'd0,bank,!non_backdrop && line_mask[3] && !line_mask[0],2'b0,line_mask[4]"))
    if k!='cool':return
    edit(b/'nes_native_compact181.sv',
         ('maps[0:1503]','maps[0:2015]'),("11'd1280","11'd1792"),("11'd1088","11'd1408"),
         ('selected_group<32','selected_group<42'),('selected_group>=32','selected_group>=42'),
         ('1056*15','1386*16'))
    edit(b/'nes_native_export203.sv',('group_count>32','group_count>42'))
    # Only COOL accepts full-form background plans with an explicit
    # nonempty fine-row mask. Zero suppressed plane bytes in the generator.
    edit(b/'nes_plan_batch206.sv',('plan_slot!=0&&plan_mask==255','plan_slot!=0&&plan_mask!=0'))
    edit(b/'nes_tile205.sv',('plan_slot==0||plan_mask!=255','plan_slot==0||plan_mask==0'),
         ('kind==2||(kind==1&&(index>=16||!mask[index[3:1]]))','kind==2||(kind==1&&index>=16)||!mask[index[3:1]]'))
    # Keep exact representatives for two more uniform low-plane strokes.
    # Opposite borders in different CHR banks are often byte-identical.
    edit(b/'nes_checkpoint_memory.sv',('eligible && have ?\r\n   {representative[13],fetch[62:13],representative[12:0]}',"""eligible ?
   {have?representative[13]:fetch[63],fetch[62:43],2'b00,fetch[40:13],have?representative[12:0]:fetch[12:0]}"""),
         (' assign compact_event=eligible',""" reg have_b,have_c;
 reg [7:0] mask_b,mask_c;
 reg [13:0] rep_b,rep_c;
 wire stroke=ordinary && blank[7:0]!=0 && have_line && !same_line;
 wire equal_b=stroke && have_b && mask_b==blank[7:0];
 wire equal_c=stroke && have_c && mask_c==blank[7:0];
 always @(posedge clk)
   if(clear)begin have_b<=0;have_c<=0;end
   else if(stroke && !have_b)begin
     have_b<=1;mask_b<=blank[7:0];rep_b<={fetch[63],fetch[12:0]};
   end else if(stroke && !equal_b && !have_c)begin
     have_c<=1;mask_c<=blank[7:0];rep_c<={fetch[63],fetch[12:0]};
   end
 assign compact_event=eligible"""),
         ('line_rep[12:0]} : fetch;',"""line_rep[12:0]} :
   equal_b ? {rep_b[13],fetch[62:13],rep_b[12:0]} :
   equal_c ? {rep_c[13],fetch[62:13],rep_c[12:0]} : fetch;"""))
if __name__=='__main__' and 'board' in sys.argv:
    for k in ('m5u','cool'):board(k)

def arm(mode):
    link=OUT/'trial'/mode/'link'
    copytree(BASE/'trial'/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    if mode=='debug':
        for n,c in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/n,('1465','1466',c))
    edit(src/'nes_native165.h',('maps[1056]','maps[1386]'))
    edit(src/'nes_native165.c',('!g||g>32||','!g||g>(nes_board_id==0xbf?42u:32u)||'))
    edit(src/'nes_plan_wire199.h',('!q->slot||q->mask!=255','!q->slot||q->mask<254'),
         ('(!am&&identity)','(!am&&identity&&(q->kind||q->mask==255))'))
    edit(src/'nes_native_runtime165.c', ('if(!nes_native165_prepare(r,true,transfer,s))', '''extern bool admit1466(const struct nes_native165 *,struct nes_native_video165 *);
  if(r->counts[0]>1056 && !admit1466(r,s->video))r->obj_check913=2;
  if(!nes_native165_prepare(r,true,transfer,s))'''))
    helper=Path(__file__).with_name('panes1466.c').read_text()
    edit(src/'nes_planner211.c',
         ('static bool build211(',helper+'\nstatic bool build211('),
         ('s->counts[0]>1056','s->counts[0]>(nes_board_id==0xbf?1386u:1056u)'),
         ('return mask|0x10;', 'return (mask&127)|0x10;'),
         ('uint32_t hi1393=(uint32_t)(s->raster[y]>>32);','''uint32_t hi1393=(uint32_t)(s->raster[y]>>32);
  if((hi1393&2048u) && (nes_board_id!=0x84 && nes_board_id!=0xbf))return fail(p,3);'''),
         ('^p->display_mask)&0xef','^p->display_mask)&0x6f'),
         (' uint32_t special_maps=0;', ''' unsigned empty1466=224;
 bool ready1466=false;
 uint32_t special_maps=0;'''),
         (' /* Regroup compact rows',''' if((nes_board_id==0x84 || nes_board_id==0xbf) && !backdrop_used &&
    (flat1378 || !s->patch_count) && (s->raster[0]>>36&24)==24){
  int code=panes1466(s,p,resident,flat1378?lines[0]:224,&empty1466);
  if(code<0)return fail(p,7);
  ready1466=code!=0;
  if(!ready1466)memset(p->hdma,0,544);
 }
 if(s->counts[0]>1056 && !ready1466)return fail(p,5);
 /* Regroup compact rows'''),
         ('retry1158:', '''if(ready1466)goto packed1466;
retry1158:'''),
         (' } /* compact groups */',' } /* compact groups */\npacked1466:'),
         (' if(solid1411){\n  for(unsigned y=0;y<224;y++){\n   p->hofs[y]=0;', ' if(solid1411 && !ready1466){\n  for(unsigned y=0;y<224;y++){\n   p->hofs[y]=0;'),
         (' bool returning1453=', ''' if(ready1466){
  fixed_x1455=false;anchored1446=true;next_offer=3;all_obj1412=false;
 }
 bool returning1453='''),
         ('if(patched(s,(unsigned)y))continue;','if(patched(s,(unsigned)y)||(unsigned)y-(empty1466&255)<8+(empty1466>>8))continue;'))
    for f in src.glob('nes_*.c'):f.touch()
if __name__=='__main__' and 'arm' in sys.argv:
    for m in ('debug','release'):arm(m)
