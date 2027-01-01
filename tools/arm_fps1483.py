# SPDX-License-Identifier: MIT
"""Prepare the pair from the verified 1482 trees."""
from arm_fps1482 import OUT as PRIOR,edit,copytree,copyfile,patch,review
from pathlib import Path
import sys

OUT=PRIOR.parent/'nes-window1483'

def debug(src):
    edit(src/'nes_checkpoint112.c',('1482','1483',2))
    # Retired movement-only metadata was overwritten by the RUN header.
    b=src/'nes_budget210.c'
    s=b.read_text()
    s=s[:s.index('/* One 5.5 second')]+'''void dq4_loaded(unsigned slot,uint32_t rom,uint32_t serial,uint32_t crc){}
void dq4_new_session(void){}
void block1029(unsigned begin,unsigned gen,unsigned n,const uint32_t *t){}
void input900(uint16_t g){}
void finish_header950(void){}
void e0900(uint16_t gen,unsigned bank){}
void nes_budget210_reset(void){
 memset(log900p,0,sizeof *log900p);
'''+s[s.index('memset(&nes_budget210,0,'):]
    s=s.replace(' staged_bytes+=q->kind==1?32:16;', '').replace('record900(elapsed,v);','').replace('b[B210_REUSE_PLAN]++;b','b[B210_REUSE_PLAN]++;\n b')
    b.write_bytes(s.encode())
    edit(src/'nes_runtime_board165.inc',('buf[1]=1482;', 'buf[1]=1483;'),
         ('if(!trace1480()){memcpy(buf+392', '''if(native_runtime165.video_error==5){
   /* Terminal planner fault only. Save input geometry in lieu of the
    * per-second map samples, preserving the ACK ring and counters. */
   const struct nes_native165 *r=native_runtime165.receiver;
   memcpy(buf+392,r->counts,12);
   memcpy(buf+395,r->rows,224);
   memcpy(buf+467,r->exceptions,512);
  }else if(!trace1480()){memcpy(buf+392'''))
    (src/'nes_h1_stm32.c').touch()

def planner(plan):
    edit(plan,('''bool solid1411=!wave && !s->counts[2] && !s->counts[3] && palettes==1 &&
     (!s->patch_count || flat1378) && !different1393(s->palette,s->palette+1,15);''',
    '''/* If every possible background index resolves to the backdrop,
  * no plane switch, scroll or CHR remap can change the visible color.
  * All raw lines must independently match. No sprites or second palette. */
 bool solid1411=!s->counts[2] && palettes==1 &&
     flat1473==((1u<<raw_count)-1) && !different1393(s->palette,s->palette+1,15);'''),
    ('for(unsigned y=0;y<224;y++){\n  unsigned slot=raw1055', 'for(unsigned y=0;!solid1411 && y<224;y++){\n  unsigned slot=raw1055'),
    (' if(solid1411){\n  for(unsigned i=0;i<s->counts[0];i++)',''' if(solid1411){
  for(unsigned i=0;i<s->counts[3];i++)
   if(!tile(s,s->exceptions[i]>>19,1))return fail(p,6);
  for(unsigned i=0;i<s->counts[0];i++)'''))

    # The ordinary path, including translated screens, keeps the 32-row
    # limit. Only the final compact pass can spill into an unused page.
    edit(plan,('first[32],end[32],bank[32]', 'first[40],end[40],bank[40]'),
        ('if(groups==32u-backdrop_used)', 'if(groups==(compact1158==2 && !backdrop_used ? 40u : 32u-backdrop_used))'),
        (' if(compact1158==2)memset(p->hdma,0,224);',''' if(compact1158==2)memset(p->hdma,0,224);
 /* Groups i and i+32 share one physical Y only if each uses exactly
  * 32 cells. Include every alias in the fine-X check. Raw rows have
  * independent scroll and are never moved. No early map offer when
  * groups>32. The collector translation gate above must have passed. */
 if(groups>32)for(unsigned y=0;y<224;y++){
  if(patched(s,y))continue;
  unsigned id=((p->vofs[y]+y+1u)>>3)&63u;
  if((id&31)<groups-32){
   if(p->hofs[y]&7)return fail(p,5);
   p->hofs[y]=(id&32)*8;
  }
 }'''),
        ('unsigned bridge1455=32;', 'unsigned bridge1455=64;'),
        ('bridge1455==32','bridge1455==64',2),('bridge1455!=32','bridge1455!=64'),
        ('unsigned gap1378=32;', 'unsigned gap1378=groups>32?64:32;'),
        ('unsigned spare1475=32;', 'unsigned spare1475=64;'),
        ('spare1475==32','spare1475==64',2),
        ('  if(!compact1158){\n   unsigned y=first[g];','''  if(groups>32 && row1309<groups-32){
   if(!tile(s,s->maps[(s->rows[first[g]]>>3)*33+32]&16383,1))return fail(p,6);
   width1306=32;
  }else if(!compact1158){
   unsigned y=first[g];'''))

def prepare():
    dst=OUT/'fixed'
    for m in ('release','debug'):
        src=dst/m/'link/src'
        copytree(PRIOR/'fixed'/m/'link',src.parent,dirs_exist_ok=True)
        if m=='debug':debug(src)
        planner(src/'nes_planner211.c')
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
