# SPDX-License-Identifier: MIT
"""Own the completed scroll across a bounded pre-CS retry in the direct receiver."""
from pathlib import Path
import sys
from stage_nes_lead1230 import stage as prior,once,run

def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    s=once(rt.read_text(),"static volatile struct issue1229 issue1229;","""static volatile struct issue1229 issue1229;
static uint8_t scroll1231[21];
/* Only the direct consumer borrows the previous owner while receiving.
 * No alias of video scratch survives. The conventional sink keeps its
 * full HDMA and scroll_issued semantics. */
static bool handoff1231(struct nes_native_runtime165 *s){
 struct nes_native_video165 *p=s->video;
 struct nes_native165 *r=s->receiver;
 if(issue1229.rows || s->sink.state!=NES_SINK165_BUILD ||
    r->state!=NES_NATIVE165_RECEIVING || r->counts[1] || r->at[1]!=160 ||
    r->ready183 || !r->status183[0])return true;
 if(issue1229.serial && issue1229.serial==s->sink.serial)
   return issue1229.generation==s->sink.generation || fail(s,NES_RUNTIME165_DISPLAY);
 if(!p || !p->valid || p->generation!=s->sink.generation || !s->sink.serial ||
    p->hdma_size<21 || p->hdma_size>sizeof p->hdma || p->hdma[20] ||
    s->sink.error || p->scroll_issued)return fail(s,NES_RUNTIME165_DISPLAY);
 memcpy(scroll1231,p->hdma,sizeof scroll1231);
 issue1229.source=r->generation;
 issue1229.serial=s->sink.serial;
 issue1229.generation=p->generation;
 issue1229.rows=scroll1231;
 return true;
}""")
    s=once(s," if(!issue1229.phase){",""" if(!issue1229.phase || issue1229.phase==4){
   if(s->sink.state!=NES_SINK165_BUILD || s->sink.error ||
      s->sink.generation!=issue1229.generation || s->sink.serial!=issue1229.serial)
     return fail(s,NES_RUNTIME165_DISPLAY);
   uint32_t stamp;
   memcpy(&stamp,r->status183+4,4);
   if(r->counts[1] || r->at[1]!=160 || r->ready183 || !r->status183[0])
     return fail(s,NES_RUNTIME165_DISPLAY);""")
    s=once(s,"   if(r->counts[1] || r->at[1]!=160 || r->ready183 || !r->status183[0])return true;","")
    s=once(s,"   if(!w->transfer(w->ctx,tx,rx,sizeof tx))", """   /* No SPI has begun at this point. Return once to the outer RUN
    * guard. Never retry a transfer whose acceptance may be ambiguous. */
   uint32_t age=nes_cost471_now()-stamp;
   /* Relative to the CRC-checked empty status. Leave at least 300
    * cycles after the measured callback + CS setup on the first edge.
    * No reservation survives the second edge. */
   if(age>7200)return fail(s,NES_RUNTIME165_DEADLINE);
   if(!issue1229.phase && age>2900){issue1229.phase=4;return true;}
   if(!w->transfer(w->ctx,tx,rx,sizeof tx))""")
    s=once(s,"   issue1229.phase=0;issue1229.rows=NULL;","""   if(s->sink.serial!=issue1229.serial || s->sink.generation!=issue1229.generation)
     return fail(s,NES_RUNTIME165_DISPLAY);
   /* E0 only retires the scroll. Keep BUILD and the serial receipt. */
   issue1229.phase=0;issue1229.rows=NULL;""")
    s=once(s," if(!output1229(s))return false;",""" if(!handoff1231(s) || !output1229(s))return false;
 if(issue1229.phase==4)return true;""")
    s=once(s," issue1229.rows=NULL;issue1229.phase=0;"," issue1229.rows=NULL;issue1229.phase=0;issue1229.serial=0;")
    rt.write_text(s)

if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
