# SPDX-License-Identifier: MIT
"""1449 uses weave. Other variants are reproducible timing experiments only."""
import shutil
import sys
from prepare_boards1311 import edit
from prepare_cart1448 import ARM as BASE, OUT as PRIOR, MODES, GAMES, rom

OUT=PRIOR.parent/'nes-window1449'
ARM=OUT/'weave'

# No extra transfer on the zero-only path. No planner scratch references
# outlive this callback. Only the established final ACK can establish history.
MAP=""" if(p->sent || !p->count || p->count>=14 || p->bytes>208)return true;
 if(!nes_plan200_end(p))return false;
 /* The BG map and the OBJ list are now immutable. END has reached E9.
  * Use one known free slot while the producer is working. The next
  * producer check still retires any outstanding tile through bulk_until. */
 if(p->bank_history==1 && s->sink.serial>2 && !s->video->patch_count &&
    s->sink.map_next<64 && (uint16_t)(p->window->sent-p->window->retired)<3){
  uint64_t rows=s->resident->map_stale[s->resident->target]|s->video->map_dirty;
  if(rows)return map527(&s->sink,s->video,rows,4);
 }
 return true;"""

def prepare(name,mode):
    assert name in ('prime','overlap','trial','reuse','compact','pipeline','advance','head','weave','busy') and mode in MODES
    link=OUT/name/mode/'link'
    shutil.copytree(BASE/mode/'link',link,dirs_exist_ok=True)
    src=link/'src'
    runtime=src/'nes_native_runtime165.c'
    sink=src/'nes_native_sink165.c'
    if mode=='debug':
        for path,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
            edit(src/path,('1448','1449',n))
        # Trigger only the debug probe. No time or ROM condition in scheduling.
        edit(runtime,('s->frames>1 && now-prev>5040000u','last1374>=5500u && now-prev>3780000u'))
    if name=='prime':
        key='  uint64_t rows=r->map_stale[r->target]|p->map_dirty;'
        edit(sink,(key,key+"""
  if(rows && s->serial>2 && s->plan->bank_history==1 &&
     !s->plan->sent && s->plan->count>1 && !nes_plan549_first(s->plan))return fail(s,5);"""))
    if name in ('overlap','trial','compact','pipeline','advance','head','weave','busy'):
        edit(runtime,(' return p->sent || !p->count || p->count>=14 || p->bytes>208 || nes_plan200_end(p);',MAP))
        # Preserve long fill compression for the normal sweep. Do not
        # advance the cursor on a skipped offer. An early head never expands
        # beyond the existing three-row limit.
        edit(sink,('if(early==1 && defer1435(s))','if((early==1 || early==4) && defer1435(s))'),
             ('if(!early && (s->serial>2','if((!early || early==4) && (s->serial>2'),
             ('if(!packet_wire(s,5,2,64*g,row,2,64*run))','if(early==4)return true;\n    if(!packet_wire(s,5,2,64*g,row,2,64*run))'),
             ('(early==1||early==3||adjacent)?24:2','(early==1||early==3||early==4||adjacent)?24:2'))
    if name in ('trial','reuse'):
        edit(sink,('  * Larger OAM lists may share a stable tail only on a settled map. */',
                   '''  * A regular warm pattern-RAM map can use the same checked tail
  * even with more than 28 sprites. Skip strips and raw/split fallbacks. */'''),
             ('(p->objects && p->objects<=112/4)', '''(p->objects && (p->objects<=112/4 ||
    (s->plan && s->plan->bank_history==1 && !p->patch_count &&
     p->hdma_size==11 && (uint32_t)maps869.issued1433!=UINT32_MAX)))'''))
    if name in ('compact','pipeline','advance','head','weave','busy'):
        # All BG cells are immutable here. Do not split a producer batch. The
        # next checked E8 after an op7 still has to retire that tile. Only
        # lend a single map packet against already known window credit.
        edit(sink,(' if(op==2 && section==3 &&', ''' if(op==2 && section==2 && s->serial>2 && s->plan &&
    s->plan->bank_history==1 && s->plan->bulk_pending && s->plan->window &&
    s->plan->window->sent==s->plan->bulk_until &&
    (uint16_t)(s->plan->window->sent-s->plan->window->retired)<=2)op=24;
 if(op==2 && section==3 &&'''))
        # Never rely on the object count: prove bytes [192,512) are exactly
        # repeated, preserving the high table and the receiver's op8 bounds.
        if name=='compact':
            edit(sink,(' if(!objects || different1393(b+112,b+116,396))', ''' if(objects && s->plan && s->plan->bank_history==1 && s->serial>2 &&
    different1393(b+112,b+116,76) && !different1393(b+192,b+196,316))
  return packet(s,2,4,0,b,192)&&packet_wire(s,8,4,192,b+192,4,320)&&packet(s,2,4,512,b+512,32);
 if(!objects || different1393(b+112,b+116,396))'''))
        # Service the remaining input on a checked idle receipt, never ahead of
        # the first ACK check, and leave the old 40-block ceiling unchanged.
        edit(runtime,('s->prefetch_left>21','s->prefetch_left>13'),
             ('three groups of 4','five groups of 4'),('11, 15, 19','11, 15, 19, 23, 27'))
        if name in ('advance','head'):
            edit(sink,('if(s->plan && op>=2', '''if(op==2 && section==3 && s->plan && s->plan->bank_history==1 &&
    s->serial>2 && s->plan->window && s->plan->window->last[1]==2 &&
    s->plan->ending && !s->plan->finished && !s->plan->bulk_pending &&
    !nes_plan200_progress(s->plan,NES_FINAL553))return fail(s,5);
 if(s->plan && op>=2'''))
        if name in ('weave','busy'):
            # Only the first CGRAM packet can use this offer. Leave a real
            # packet between two tile requests instead of draining END first.
            edit(sink,('if(s->plan && op>=2', '''if(op==2 && section==3 && !at && s->plan && s->plan->bank_history==1 &&
    s->serial>2 && s->plan->window && s->plan->window->last[1]==2 &&
    s->plan->ending && !s->plan->finished && !s->plan->bulk_pending){
  if(!nes_plan200_progress(s->plan,NES_ORDINARY553))return fail(s,5);
  if(s->plan->bulk_pending)op=24;
 }
 if(s->plan && op>=2'''))
        if name=='busy':
            # No input during planning. Extra reads only after checked END
            # and only one at a time on a full non-advancing queue.
            edit(runtime,('if(r->state==NES_NATIVE165_COMMITTED)s->prefetch_left=7;', '''if(r->state==NES_NATIVE165_COMMITTED){
   s->prefetch_left=7;
   if(reason==0 && !progress && s->plan.finished && s->plan.bank_history==1 &&
      s->resident->prepared && s->sink.serial>2 && s->transport.last[1]==2){
    uint64_t mask=s->resident->map_upload;
    if(__builtin_popcount((uint32_t)mask & (uint32_t)(mask>>32))>=24)s->prefetch_left=17;
   }
  }'''))
        if name=='head':
            edit(sink,('512,!r->map_upload && p->objects>28','512,(!r->map_upload || (s->plan && s->plan->bank_history==1 && s->serial>2)) && p->objects>28'))
    for path in src.glob('nes_*.c'):path.touch()

if __name__=='__main__':
    for task in sys.argv[1:] or [ARM.name+'/'+m for m in MODES]:
        prepare(*task.split('/'))
