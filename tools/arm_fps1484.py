# SPDX-License-Identifier: MIT
"""Keep wave groups intact during the scanline-level CHR retry."""
from arm_fps1483 import OUT as PRIOR,edit,copytree,copyfile,patch,review
import sys

OUT=PRIOR.parent/'nes-window1484'

def planner(plan):
    edit(plan,('(!wave || prior_fine==8)', '(compact1158==2 ? !p->hdma[224+g] : !wave || prior_fine==8)'),
         ('for(unsigned i=0;i<224;i++)if((s->raster[i]>>15)&31)return fail(p,5);',
          '''for(unsigned i=0;i<224;i++)if((s->raster[i]>>15)&31){
     if(!wave)return fail(p,5);
     /* Preserve continuous wave spans. If a source also has plane
      * exceptions, share only its unshifted identity lines. Translated
      * lines always reach the wave builder through the dx guard. */
     unsigned source=s->rows[i]>>3;
     p->hdma[224+source]=!(special_maps&(1u<<source));
    }'''),
         ('    wave=false;\n',''),
         ('if(compact1158==2)memset(p->hdma,0,224);','if(compact1158==2)memset(p->hdma,0,256);'),
         ('The collector translation gate above must have passed.', 'No translated line may use a paired page.'),
         ('if(p->hofs[y]&7)return fail(p,5);','if((p->hofs[y]&7) || ((s->raster[y]>>15)&31))return fail(p,5);'))

def prepare():
    dst=OUT/'fixed'
    for m in ('release','debug'):
        src=dst/m/'link/src'
        copytree(PRIOR/'fixed'/m/'link',src.parent,dirs_exist_ok=True)
        if m=='debug':
            edit(src/'nes_checkpoint112.c',('1483','1484',2))
            edit(src/'nes_runtime_board165.inc',('buf[1]=1483;', 'buf[1]=1484;'),
                 ('per-second map samples, preserving the ACK ring and counters.', 'waits and samples, preserving the ACK ring and SPI counters.'),
                 ('''memcpy(buf+392,r->counts,12);
   memcpy(buf+395,r->rows,224);
   memcpy(buf+467,r->exceptions,512);''',
                  '''memcpy(buf+98,r->counts,12);
   memcpy(buf+101,(const uint8_t *)r+offsetof(struct nes_native165,rows),288);
   memcpy(buf+173,(const uint8_t *)r+offsetof(struct nes_native165,raster),2304);'''))
            # The traced profiles overwrite the D2 prefix at the same peak
            # with the final map/receipt sample. Retain the timing endpoints.
            edit(src/'nes_native_runtime165.c',
                 ('ptrcache[1865]=1;',''),
                 ('''  if(ok && opcode==0xd2 && ptrcache[1865]<0x1000000)
   ptrcache[1865]=(ptrcache[1865]<<8)|(rx[5]>>1);
''',''),
                 ('''  bool timed_ms=!movement_slot && (capture1474 || nes_board_id==0x85 || nes_board_id==0x8f);
  uint32_t stamps=timed_ms && ptrcache[1865]>=0x1000000 ? ptrcache[1865]<<8 : 0;
''',''),
                 ('window[2]=stamps|','window[2]='))
            (src/'nes_h1_stm32.c').touch()
        planner(src/'nes_planner211.c')
    copyfile(PRIOR/'fixed/selectors.json',dst/'selectors.json')

if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        with patch.object(review,'OUT',OUT):review.check('fixed',sys.argv[1])
