# SPDX-License-Identifier: MIT
"""1286. Interleave dense inactive-page packets with a complete compact tile batch."""
import sys
from unittest.mock import patch
import stage_nes_joint1284 as parent
from stage_nes_joint1278 import once
from receiver_nes_joint1285 import ROOT as PREV

ROOT=PREV.with_name('nes-window1286')

def make(trial,mode):
    assert trial in ('pair','yieldmap','front')
    with patch.object(parent,'ROOT',ROOT/trial):
        parent.make('row',mode)
    src=ROOT/trial/'row/literal/paced/merge/B03'/mode/'link/src'
    f=src/'nes_plan_service200.c'
    s=f.read_text()
    # The first compact run owns slot zero. It needs no ROM fetch.
    # Rotate it behind the actual CHR requests before generating both CRCs.
    # A full queue still drains at 15 records and END remains last.
    s=once(s,'!p->sink->map_next && p->count<15',
        '(!p->sink->map_next || (p->sink->map_pair683 && p->buffer[4]==0x82 && long_page1283(p))) && p->count<15')
    s=once(s,'p->sent<=2 && p->count==7','p->sent && p->sent<=2 && p->count==7')
    s=once(s,'p->sent<=2 && ((p->count==8','p->sent && p->sent<=2 && ((p->count==8')
    s=once(s,' unsigned n=p->bytes;uint8_t *b=p->buffer;', ''' unsigned n=p->bytes;uint8_t *b=p->buffer;
 if(!p->sent && p->bank_history==2 && p->count>=8 && b[4]==0x82 && !p->ending){
  uint8_t z[3];memcpy(z,b+4,3);memmove(b+4,b+7,n-3);memcpy(b+n+1,z,3);
 }''')
    # The second cold bank has no reuse. Limit its compact BG burst to
    # 192 bytes of tiles so the other bank can turn around earlier.
    s=once(s,' if(p->count<15 || !p->obj_start)return true;', ''' if(p->bank_history==1 && p->count==12 && p->bytes==84 && p->obj_start==84)return flush(p);
 if(p->count<15 || !p->obj_start)return true;''')
    # Beyond one four-head window use the checked split lease for a
    # simultaneous descriptor and producer credit, or consume first.
    s=once(s,'(p->ending || bg675(p)))result|=1;',
        '(p->ending || (bg675(p) && (p->split1282 || p->sink->sequence<4))))result|=1;')
    f.write_text(s)

    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),' return nes_plan549_first(&s->plan);',''' struct nes_plan200 *p=&s->plan;
 if(!p->sent && p->count>4 && p->bank_history==2 && p->sink->map_next && p->buffer[4]==0x82){
  p->early=true;
  return true;
 }
 return nes_plan549_first(p);''')
    # The three remaining packets fit behind one outstanding bulk.
    # If another left fragment is due, wait for real right-page credit.
    s=once(s,' return p->sent || !p->count', ''' if(s->sink.left1286){
  if(p->bulk_pending && !nes_plan200_valid(p))return false;
  if(!map527(&s->sink,s->video,s->resident->map_stale[s->resident->target]|s->video->map_dirty,3))return false;
  if((uint32_t)(s->resident->map_stale[s->resident->target]|s->video->map_dirty)>>s->sink.left1286){
   uint8_t receipt[12];
   if(!nes_window184_drain(p->window,receipt))return false;
  }
  s->sink.map_next=s->sink.left1286;
  return true;
 }
 return !s->video->scroll_issued || p->sent || !p->count''')
    f.write_text(s)

    f=src/'nes_planner211.c'
    s=once(f.read_text(),'if(p->scroll_issued && resident->finish_obj','if(resident->finish_obj')
    s=once(s,' unsigned at=0;\n for(unsigned y=0;y<224;){',''' if(resident->offer_map && !resident->offer_map(resident->ctx,true))return fail(p,7);
 unsigned at=0;
 for(unsigned y=0;y<224;){''')
    s=once(s,'  unsigned cell=s->maps[map_base+x];','''  /* A nonzero slot came from tile() in this committed capture. The
   * palette and scroll for this row still have to be applied. */
  if(!exceptional && resident->serial>2){
   for(;x<33;x++){
    unsigned cell=s->maps[map_base+x],tag=cell&16383;
    if(tag>=s->ntiles)return fail(p,6);
    uint16_t slot;memcpy(&slot,p->hdma+2*tag,2);
    if(!slot)break;
    unsigned col=(first_column+x)&63;
    unsigned a=(col>>5)*1024+g*32+(col&31);
    map_word185(p,a*2,slot|((bank[g]*4+(cell>>14))<<10)|0x2000);
   }
   if(x==33)break;
  }
  unsigned cell=s->maps[map_base+x];''')
    f.write_text(s)

    f=src/'nes_native_sink165.h'
    f.write_text(once(f.read_text(),'uint8_t map_next;','uint8_t map_next,left1286;'))
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),'s->map_next=0;','s->map_next=0;s->left1286=0;')
    s=once(s,' if(s->plan->bulk_pending)return true;',
        ' if(s->left1286 || (s->plan->bank_history==2 && !s->plan->sent && s->plan->count>=8) || s->plan->bulk_pending)return true;')
    # All BG writes must be final before jumping pages. No implicit
    # completion for holes or an unconfirmed dirty mask. The prefix of
    # 15 rows leaves three DATA packets for the end-of-OBJ callback.
    s=once(s,' if(s->map_next>=64)return true;', ''' if(final && !p->hdma_size){
  uint64_t rows=r->map_stale[r->target]|p->map_dirty;
  if(s->map_next && s->map_next<32 && !s->plan->sent && s->plan->count>=8 &&
     s->plan->bank_history==2 && !s->plan->bulk_pending &&
     (uint32_t)(rows>>32)==0xffffff){
   s->left1286=s->map_next;s->map_next=32;
   return map527(s,p,rows&((UINT64_C(1)<<47)-1),3);
  }
  return true;
 }
 if(s->left1286 || s->map_next>=64)return true;''')
    s=once(s,' if(!final){\n  if(!mask', ''' if(!final && s->map_next && s->map_next<32 && s->plan->bank_history==2 &&
    !s->plan->sent && s->plan->count>=5 && ((mask>>32)&63)==63)return true;
 if(!final){
  if(!mask''')
    s=once(s,' bool pairable=early!=1',' if(s->left1286 && s->map_next<32)mask&=~(UINT64_C(0xffffff)<<32);\n bool pairable=early!=1')
    if trial!='pair':
        s=once(s,'if(s->left1286 && s->map_next<32)','if(s->left1286 && early!=3)')
        s=once(s,' if(op==8 && s->plan', ''' if(op==3 && s->plan && s->plan->window && s->plan->bank_history==2 &&
    s->plan->sent>4 && s->plan->window->last[0]==7 && s->plan->bulk[3] &&
    !wait_map880(s->plan->window,8))return fail(s,5);
 if(op==8 && s->plan''')
    if trial=='front':
        # Negative control: with a short left packet, prioritize the tile
        # request over the entire right page. Still use checked credit.
        s=once(s,'   return map527(s,p,rows&','   if(!s->map_pair683)return true;\n   return map527(s,p,rows&')
        s=once(s,'s->plan->count>=5 && ((mask>>32)','(s->plan->count>=5 || !s->map_pair683) && ((mask>>32)')
        f.write_text(s)
        f=src/'nes_plan_service200.c'
        s=once(f.read_text(),'p->sink->map_pair683 && p->buffer[4]==0x82','p->buffer[4]==0x82')
    f.write_text(s)


if __name__=='__main__':make(*sys.argv[1:3])
