# SPDX-License-Identifier: MIT
"""Keep aligned NROM rows at physical positions across vertical scroll."""
import sys
from unittest.mock import patch
import stage_nes_slots1307 as prior
from stage_nes_hybrid1275 import once

ROOT=prior.root(1308).with_name('nes-window1309')
def link(trial):
    return ROOT/trial/prior.link(1308).relative_to(prior.root(1308)/prior.trial(1308))

def stage(mode,trial):
    path=link(trial)
    with patch.object(prior,'root',lambda _:ROOT),patch.object(prior,'trial',lambda _:trial):
        prior.stage(1308,mode)
    src=path/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            data=old=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1308')
                data=data.replace(prefix+b'1308',prefix+b'1309')
            if old!=data:f.write_bytes(data)
        assert count==7
    f=src/'nes_planner211.c'
    s=once(f.read_text(),'unsigned width1306=33;','unsigned width1306=33,origin=0;')
    s=once(s,'    width1306=32;', '''    width1306=32;
    /* A permutation of the 32 physical rows. The coarse Y is only a
     * placement hint. Every word still goes through map_word185, and
     * the same translation applies to each line including split groups. */
    origin=(s->raster[0]>>5)&31;
    for(i=0;i<224;i++)p->vofs[i]=(p->vofs[i]+8*origin)&1023;''')
    s=once(s,'  if(resident->offer_map && g>=next_offer){','''  unsigned row1309=(g+origin)&31;
  /* A wrapped tail owns low addresses. No prefix offer until the
   * complete map is immutable when addresses are not monotonic. */
  if(resident->offer_map && origin+groups<=32 && g>=next_offer){''')
    a=s.index('  unsigned row1309=')
    b=s.index('row549_done:',a)
    body=s[a:b]
    assert body.count('+g*32')==4 and body.count('+reuse*32')==1
    body=body.replace('+g*32','+row1309*32').replace('+reuse*32','+((reuse+origin)&31)*32')
    f.write_text(s[:a]+body+s[b:])
    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),'   if(reason!=2)break;', '''   /* Recheck the first two display receipts between at most four
    * complete borrowed blocks. Never split D1/CRC/D2/confirmation. */
   if(reason!=2 || (nes_board_id==0xa7 && s->frames<2 && (s->prefetch_left&3)==1))break;''')
    if mode=='debug':
        s=once(s,'s->started=ticks(ctx);','''s->started=ticks(ctx);
 if(nes_board_id==0xa7){
  _Static_assert(4*(1832+12*5+1)<=sizeof *log900p,"peak tail");
  memset(ptrcache+1832,0,12*20);
  ptrcache[1892]=nes_cost471_now();
 }
 ''')
        s=once(s,'  if(nes_board_id==0xa7 && nes_budget210.bin==3){','''  if(nes_board_id==0xa7){
   uint32_t now=nes_cost471_now(),prev=ptrcache[1892];
   uint32_t *peak=ptrcache+1832+5*nes_budget210.bin;
   ptrcache[1892]=now;
   if(now-prev>peak[0]){
    peak[0]=now-prev;
    peak[1]=s->frames | (uint32_t)s->generation<<16;
    peak[2]=committed950-prev;
    peak[3]=cost_mark471-committed950;
    peak[4]=now-cost_mark471;
   }
  }
  if(nes_board_id==0xa7 && nes_budget210.bin==3){''')
        s=s.replace('3008+192*24','3008+180*24').replace('if(k<192)','if(k<180)')
    f.write_text(s)
    for file,names in [('nes_resident211',['reset','begin','commit']),('nes_planner211',['plan'])]:
        f=src/(file+'.c')
        s=f.read_text()
        for name in names:
            n=('void ' if name=='reset' else 'bool ')+('nes_native_video211_' if name=='plan' else 'nes_resident211_')+name+'('
            s=once(s,n,'__attribute__((noipa,externally_visible)) '+n)
        f.write_text(s)
    for obj in ('usbinterface','usbcore','cdcuser'):
        f=next(src.rglob(obj+'.c'))
        f.touch()  # The seed tree contains cached non-LTO objects.
    mk=src/'Makefile'
    mk.write_text(mk.read_text()+'\n$(OBJDIR)/nes_resident211.o $(OBJDIR)/nes_planner211.o $(OBJDIR)/nes_cf86_session094.o $(OBJDIR)/usbinterface.o $(OBJDIR)/usbcore.o $(OBJDIR)/cdcuser.o : CFLAGS += -flto -Oz\n')

if __name__=='__main__':stage(*sys.argv[1:])
