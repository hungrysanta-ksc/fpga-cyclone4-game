# SPDX-License-Identifier: MIT
"""Overlap horizontal map transfers and tile service with unchanged receiver and credits."""
import shutil
import sys
from prepare_fps1436 import ARM as BASE, MODES, IDS, ACTIVE, edit

PRIOR=BASE.parent
OUT=PRIOR.parent/'nes-window1437'
ARM=OUT/'pan'


def pipeline(src):
    # Keep two slots of pre-roll, then let OBJ fill the original E9.
    # No additional ZERO / END transaction. Reuse the normal DATA sender
    # (including NES_MAP553) only once END has been produced.
    edit(src/'nes_native_sink165.c',
         ('bool rows1433(','''static bool pan1437(const struct nes_native_sink165 *s,const struct nes_native_video165 *p){
 return LEFT1435 && maps869.regular && maps869.keep && !maps869.offer &&
        s->serial>2 && s->displayed && !s->hold1287 && !s->left1286 &&
        !p->patch_count && p->vofs[0]==maps869.last_y &&
        ((p->hofs[0]-maps869.last_x+8u)&511u)<=16 &&
        s->plan && s->plan->window && s->plan->bank_history;
}
bool rows1433('''),
         (' if(defer1435(s) || row>29', ''' if(maps869.issued1433 && __builtin_popcount((uint32_t)maps869.issued1433)>=6 && pan1437(s,p))return true;
 if(defer1435(s) || row>29'''),
         ('bool nes_sink527_early(','''/* The BG map is now immutable. Only move ordinary, full-credit
 * DATA heads across palette construction. Preserve map_next, including
 * at a wrapped page seam, so the final sweep never issues a row twice. */
bool tail1437(struct nes_native_sink165 *s,struct nes_native_video165 *p,uint64_t rows){
 if(!pan1437(s,p) || !s->plan->ending || (rows>>32) ||
    __builtin_popcount((uint32_t)rows)<24)return true;
 for(unsigned n=0;n<7;n++){
  unsigned at=s->map_next&127;
  if(at>=32 || !((uint32_t)(rows & ~maps869.issued1433)>>at))break;
  if(!map527(s,p,rows,4))return false;
  if((s->map_next&127)<=at)break;
 }
 return true;
}
bool nes_sink527_early('''),
         (' if(s->left1286 || s->map_next>=64)return true;', ''' if(s->left1286 || s->map_next>=64)return true;
 if(!final && !s->plan->sent && s->map_next>=6 && s->map_next<32 && pan1437(s,p))return true;'''),
         ('bool pairable=early!=1 &&','bool pairable=early!=1 && early!=4 &&'))
    edit(src/'nes_native_runtime165.c',
         (' return p->sent || !p->count || p->count>=14 || p->bytes>208 || nes_plan200_end(p);',
          ''' if(p->sent || !p->count || p->count>=14 || p->bytes>208)return true;
 if(!nes_plan200_end(p))return false;
 extern bool tail1437(struct nes_native_sink165 *,struct nes_native_video165 *,uint64_t);
 return tail1437(&s->sink,s->video,s->resident->map_stale[s->resident->target]|s->video->map_dirty);'''))


def prepare(trial):
    assert trial in ('tail','overlap','prime','flow','pan')
    for mode in MODES:
        dst=OUT/trial/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        src=dst/'src'
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_checkpoint112.c',2),('nes_budget210.c',1)]:
                edit(src/name,('1436','1437',n))
        if trial in ('flow','pan'):
            pipeline(src)
            if trial=='pan':
                # Avoid serializing two WRAM scans. The OAM head's count
                # is only a hint; transmit the full canonical metadata.
                edit(src/'nes_planner211.c',
                     ('nes_native_video165 *,bool);','nes_native_video165 *,bool,unsigned);'),
                     ('nes_turn1436(p,regular1433);','nes_turn1436(p,regular1433,s->counts[2]);'))
                edit(src/'nes_native_sink165.c',
                     ('nes_native_video165 *p,bool regular){','nes_native_video165 *p,bool regular,unsigned actors){'),
                     ('h->offer=h->pair || (h->recent_y && dx);',
                      'h->offer=h->pair || (dx && (h->recent_y || (actors && actors<=28)));'),
                     (' bool reuse=same&&',''' /* Only after an actual checked full-height strip. Never
  * infer equality from actor count or update either ACK here. */
 bool strip1437=LEFT1435 && maps869.offer && (uint32_t)maps869.issued1433==UINT32_MAX;
 bool reuse=!strip1437 && same&&'''))
            for f in src.glob('nes_*.c'):
                f.touch()
            continue
        # map527(early=1) sends at most one existing packet. The first
        # cursor may point past 128 when credit was previously unavailable.
        prime='' if trial=='tail' else '''
 if(!q->sent && q->count && PRODUCTIVE && !nes_plan549_first(q))return fail(s,5);'''.replace(
            'PRODUCTIVE','true' if trial=='prime' else '(q->count>1 || q->buffer[4]!=0x82)')
        helper='''/* All BG rows are now immutable. On a repeated horizontal step
 * bridge the gap between the row callbacks and OBJ production. Leave
 * the final batch for END and never wait for a queue slot here. */
static bool pan1437(struct nes_native_sink165 *s,struct nes_native_video165 *p,uint64_t rows){
 struct nes_plan200 *q=s->plan;
 if(!LEFT1435 || !maps869.regular || maps869.offer || !maps869.keep ||
    s->serial<=2 || !s->displayed || s->hold1287 || s->left1286 ||
    !q || !q->window || !q->bank_history || q->split1282 || q->ending ||
    q->bulk_pending || q->bulk_valid || p->patch_count || (rows>>32) ||
    maps869.last_y!=p->vofs[0] || ((p->hofs[0]-maps869.last_x+8u)&511u)>16 ||
    __builtin_popcount((uint32_t)rows)<24)return true;
 uint32_t left=(uint32_t)(rows & ~maps869.issued1433);
 unsigned cursor=s->map_next&127;
 if(cursor>=32 || !(left>>cursor))return true;PRIME
 for(unsigned n=0;n<3;n++){
  if(__builtin_popcount(left>>cursor)<=3)break;
  bool room;
  if(!nes_window532_room(q->window,&room))return fail(s,5);
  if(!room || q->bulk_pending || q->bulk_valid)break;
  if(q->sent){
   if(!nes_plan527_map_credit(q,&room))return fail(s,5);
   if(!room || q->bulk_pending || q->bulk_valid)break;
  }
  if(!nes_plan200_valid(q) || !map527(s,p,rows,1))return fail(s,5);
  unsigned next=s->map_next&127;
  if(next<=cursor || next>=32)break;
  cursor=next;
 }
 return true;
}
'''.replace('PRIME',prime)
        edit(src/'nes_native_sink165.c',
             ('bool nes_sink527_early(', helper+'bool nes_sink527_early('),
             ('  if(s->map_next && s->map_next<32 && !s->plan->sent && s->plan->count>=8 &&',
              '''  if(!pan1437(s,p,rows))return false;
  if(s->map_next && s->map_next<32 && !s->plan->sent && s->plan->count>=8 &&'''))
        for f in src.glob('nes_*.c'):
            f.touch()


if __name__=='__main__':
    for name in sys.argv[1:] or [ARM.name]:
        prepare(name)
