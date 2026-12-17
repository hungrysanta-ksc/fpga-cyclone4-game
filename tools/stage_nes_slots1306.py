# SPDX-License-Identifier: MIT
"""NROM single-page aligned maps, checked idle pacing, and transition trace."""
import sys
from unittest.mock import patch
import stage_nes_slots1304 as pair
from stage_nes_hybrid1275 import once

ROOT=pair.root(1305).with_name('nes-window1306')
def link(trial='trial06'):
    return ROOT/trial/pair.link(1305).relative_to(pair.root(1305)/'paired')

def stage(mode,trial='trial06'):
    target=link(trial)
    with patch.object(pair,'root',lambda _:ROOT),patch.object(pair,'link',lambda *_:target):
        pair.stage(1305,mode,trial)
    src=target/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            old=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1305')
                data=data.replace(prefix+b'1305',prefix+b'1306')
            if old!=data:f.write_bytes(data)
        assert count==7
    f=src/'nes_planner211.c'
    s=once(f.read_text(),' p->groups=(uint8_t)groups;', ''' /* With no fine X and a duplicated guard word, one aligned SNES
  * page covers every pixel. Keep the full input validation and both
  * destination histories. A later scroll rebuilds every fetched word. */
 unsigned width1306=33;
 if(nes_board_id==0xa7 && !s->counts[3] && !s->patch_count && !backdrop_used){
  unsigned i=0;
  while(i<224 && !(p->hofs[i]&7))i++;
  if(i==224){
   for(i=0;i<s->counts[0] && s->maps[i]==s->maps[i+32];i+=33){}
   if(i==s->counts[0]){
    width1306=32;
    memset(p->hofs,0,sizeof p->hofs);
   }
  }
 }
 p->groups=(uint8_t)groups;''')
    a=s.index(' unsigned next_offer=3;')
    b=s.index('row549_done:')
    body=s[a:b]
    assert body.count('column225(')==4 and body.count('<33')==4
    for g in ('g','reuse'):
        body=body.replace('column225(s->raster[first['+g+']])','(p->hofs[first['+g+']]>>3)')
    body=body.replace('<33','<width1306').replace('x==33','x==width1306')
    f.write_text(s[:a]+body+s[b:])
    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),''' }else if(r->state!=NES_NATIVE165_COMMITTED){
  if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);
 }''',''' }else if(r->state!=NES_NATIVE165_COMMITTED){
  uint32_t mark1306=s->transactions;
  if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);
  /* Exactly one transaction means a checked empty foreground D0.
   * Do not pace retirement checks, prefetched input, or any successful READ.
   * Continue servicing STOP and the deadline while waiting. */
  if(nes_board_id==0xa7 && s->transactions-mark1306==1 &&
     !nes_cost474_pause(s,guard,0,false,84u*(r->state==NES_NATIVE165_IDLE?96u:48u)))return false;
 }''')
    if mode=='debug':
        s=once(s,'  nes_budget210_display(nes_trace166.last_display_tick,s->video);','''  /* Use only the unused tail of the NROM report, never the DQ4 log.
   * One entry per actual final ACK. Counters are cumulative mod 65536. */
  if(nes_board_id==0xa7 && nes_budget210.bin==3){
   unsigned k=nes_budget210.bins[3][B210_FRAMES];
   _Static_assert(3008+192*24<=sizeof *log900p,"NROM profiling tail");
   if(k<192){
    uint32_t *out=ptrcache+752+6*k;
    out[0]=s->frames | (uint32_t)s->generation<<16;
    out[1]=nes_cost471_now();
    out[2]=committed950;
    out[3]=cost_mark471;
    out[4]=(uint16_t)nes_cost471_ops[0].calls | nes_cost471_ops[6].calls<<16;
    out[5]=(uint16_t)nes_cost471_ops[5].bytes | nes_budget210.bins[3][B210_OUTPUT]<<16;
   }
  }
  nes_budget210_display(nes_trace166.last_display_tick,s->video);''')
    f.write_text(s)
    # Retain standalone checked packet and COMMIT entry points for final ELF replay.
    f=src/'nes_native165.c'
    s=f.read_text()
    for api in ('packet','prepare'):
        name='bool nes_native165_'+api+'('
        s=once(s,name,'__attribute__((noipa,externally_visible)) '+name)
    f.write_text(s)
    mk=src/'Makefile'
    mk.write_text(mk.read_text()+'\n$(OBJDIR)/nes_trace166.o $(OBJDIR)/nes_sink_trace168.o $(OBJDIR)/nes_sink_spi165.o $(OBJDIR)/nes_sink_io170.o $(OBJDIR)/nes_native165.o $(OBJDIR)/nes_native_runtime165.o $(OBJDIR)/nes_sink_window184.o $(OBJDIR)/nes_native_sink165.o $(OBJDIR)/nes_plan_service200.o : CFLAGS += -flto -Oz\n')

if __name__=='__main__':stage(*sys.argv[1:])
