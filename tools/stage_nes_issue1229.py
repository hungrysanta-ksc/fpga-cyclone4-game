# SPDX-License-Identifier: MIT
"""Stage one owner-provided scroll job at the runtime's receiver boundary."""
from pathlib import Path
import sys
from stage_nes_gap1228 import stage as prior,once,run

SERVICE="""
/* Direct-display experiment. The previous owner publishes the immutable
 * scroll pointer last. Use only this runtime's otherwise empty window.
 * Source generation and output serial belong to different namespaces. */
struct issue1229 {
 const uint8_t *rows;
 uint32_t serial;
 uint16_t generation,source;
 uint8_t phase;
};
static volatile struct issue1229 issue1229;
static bool output1229(struct nes_native_runtime165 *s){
 struct nes_sink_window184 *w=&s->transport;
 struct nes_native165 *r=s->receiver;
 if(!issue1229.rows)return true;
 if(r->generation!=issue1229.source || r->state!=NES_NATIVE165_RECEIVING)
   return fail(s,NES_RUNTIME165_DISPLAY);
 if(!issue1229.phase){
   if(r->counts[1] || r->at[1]!=160 || r->ready183 || !r->status183[0])return true;
   if(w->sent!=w->retired)return fail(s,NES_RUNTIME165_DISPLAY);
   uint8_t p[37]={2,5};
   uint32_t serial=issue1229.serial;
   uint16_t generation=issue1229.generation;
   memcpy(p+2,&w->sent,2);
   memcpy(p+4,&serial,4);
   memcpy(p+8,&generation,2);
   p[12]=21;
   memcpy(p+16,issue1229.rows,21);
   if(!nes_window184_enqueue(w,p,sizeof p))return fail(s,NES_RUNTIME165_DISPLAY);
   issue1229.phase=1;
 }else if(issue1229.phase<3 && !r->ready183 && !r->counts[1]){
   return true;
 }else{
   uint8_t ack[12];
   if(!nes_window184_drain(w,ack))return fail(s,NES_RUNTIME165_DISPLAY);
   issue1229.phase=0;issue1229.rows=NULL;
 }
 return true;
}
"""


def stage(src,out):
    prior(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    marker="bool nes_runtime165_begin("
    s=once(rt.read_text(),marker,SERVICE+marker)
    s=once(s," s->started=ticks(ctx);", " issue1229.rows=NULL;issue1229.phase=0;\n s->started=ticks(ctx);")
    # Only real polls advance the queue. Returning from WFI on another
    # IRQ can re-enter step() with no new D0 on the wire.
    marker="}else if(r->state!=NES_NATIVE165_COMMITTED && first1217(r,true)){"
    poll="if(!nes_native165_poll(r,transfer,s))return fail(s,NES_RUNTIME165_RECEIVE);"
    s=once(s,marker+"\n  "+poll, marker+"\n  "+poll+
           "\n  if(issue1229.phase && issue1229.phase<3)++issue1229.phase;")
    rt.write_text(once(s," nes_budget210_frame(s->ticks(s->ctx)-s->started);",
                      " if(!output1229(s))return false;\n nes_budget210_frame(s->ticks(s->ctx)-s->started);"))


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
