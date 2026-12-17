# SPDX-License-Identifier: MIT
"""1287. Build BG IDs in the checked input stream and defer map stores."""
import sys
from unittest.mock import patch
import stage_nes_joint1286 as parent
from stage_nes_joint1278 import once
ROOT=parent.ROOT.with_name('nes-window1287')

def make(trial,mode):
    assert trial in ('window','joined','paired','prefix') and mode in ('release','debug')
    with patch.object(parent,'ROOT',ROOT/trial):
        parent.make('front',mode)
    src=ROOT/trial/'front/row/literal/paced/merge/B03'/mode/'link/src'
    transform(src,trial)

def transform(src,trial):
    f=src/'nes_native165.c'
    s=f.read_text()
    start=s.index('  for(unsigned i=0;i<s->counts[0];i++){',s.index('static bool finish_tiles1023'))
    body=s[start:s.index('  for(unsigned i=0;i<s->counts[2];i++){',start)]
    s=once(s,body,'  if(!prepare1287(s,s->counts[0]))return false;\n')
    s=once(s,'/* Keep the original words until the last legacy block CRC has passed.', '''/* last_tile is the legacy BG cursor only until META_END resets it.
 * Back references are confined to this packet. Its original words
 * remain intact through both CRCs. The directory stays private until COMMIT. */
static bool prepare1287(struct nes_native165 *s,unsigned end){
'''+body.replace('s->counts[0]','end').replace('unsigned i=0','unsigned i=s->last_tile')+'''
 s->last_tile=end;
 return true;
}
/* Complete any trailing uncompressed words.''')
    s=once(s,'s->last_tile=65535;', 's->last_tile=wide?65535:0;')
    s=once(s,' s->at[0]+=count;s->records+=count;return true;', ''' s->at[0]+=count;s->records+=count;
 if(s->counts[2]*4>64 && !prepare1287(s,start+count))return fail(s,34);
 return true;''')
    f.write_text(s)
    # BEGIN alone in the FIFO. Finish its complete ACK before any tile or map operation.
    f=src/'nes_sink_window184.c'
    s=once(f.read_text(),'bool nes_window184_enqueue(','''bool nes_open1287(struct nes_sink_window184 *s,const uint8_t *p,unsigned n){
 if(!valid(s,p,n)||p[0]!=1||s->last[0]!=3||s->sent!=s->retired)return false;
 return send(s,p,n);
}
bool nes_window184_enqueue(''')
    f.write_text(s)
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),' if(!s->exchange(s->ctx,b,n+16,ack))',''' extern bool overlap1287(void *);
 if(op==1 && s->serial>2 && s->exchange==nes_window184_barrier && s->plan && overlap1287(s->plan->ctx)){
  extern bool nes_open1287(struct nes_sink_window184 *,const uint8_t *,unsigned);
  if(!nes_open1287(s->ctx,b,n+16))return fail(s,2);
  s->sequence++;s->state=old;return true;
 }
 if(!s->exchange(s->ctx,b,n+16,ack))''')
    s=once(s,'static bool packet_wire(', 'extern bool overlap1287(void *);\nstatic bool packet_wire(')
    s=once(s,'  if(!packet(s,2,5,offset,joined,201))return false;', '''  if(reuse && s->strip_dma_seen){
   if(!send635(s,p,r->target))return false;
   reuse=false;
  }
  if(!packet(s,2,5,offset,joined,201))return false;''')
    f.write_text(s)
    f=src/'nes_native_runtime165.c'
    s=f.read_text()
    eb=s[s.index(' if(s->plan.bank_history==2 && s->receiver->obj_page_plus_one964)'):s.index(' bool ok=nes_native_video211_plan')]
    s=once(s,eb,'')
    s=once(s,'static bool planner221(','''bool overlap1287(void *ctx){
 struct nes_native_runtime165 *s=ctx;
 return s->receiver->counts[2]*4>64;
}
bool confirm1287(void *ctx){
 struct nes_native_runtime165 *s=ctx;
 uint8_t ack[12];
 if(overlap1287(ctx) && s->sink.exchange==nes_window184_barrier &&
   (s->transport.last[0]!=1 || !nes_window184_drain(&s->transport,ack)))return false;
'''+eb+''' return true;
}
static bool planner221(''')
    s=once(s,'static bool offer527(','''bool short1287(void *ctx){
 struct nes_native_runtime165 *s=ctx;
 return (s->sink.hold1287 || s->sink.map_next) && s->sink.map_next<32 && !s->sink.map_pair683 &&
        s->plan.bank_history==2 && !s->plan.sent &&
        (((s->resident->map_stale[s->resident->target]|s->video->map_dirty)>>32)&63)==63;
}
static bool offer527(''')
    f.write_text(s)
    f=src/'nes_planner211.c'
    f.write_text(once(f.read_text(),' /* Slot0 is explicitly',''' extern bool confirm1287(void *);
 if(resident->offer_map && resident->serial>2 && !confirm1287(resident->ctx))return fail(p,7);
 /* Slot0 is explicitly'''))
    f=src/'nes_planner211.c'
    s=f.read_text()
    a=s.index(' if(resident->offer_map && !resident->offer_map(resident->ctx,true))')
    b=s.index(' /* No callback retains',a)
    tables=s[a:b]
    # A single HDMA encoder runs after all slot-to-map writes. With a
    # deferred suffix the OBJ pass precedes those writes and must not repeat.
    s=once(s,tables,' if(defer1287==groups){\ntables1287:\n'+tables+'  if(defer1287!=groups)goto done1287;\n }\n')
    s=once(s,' unsigned next_offer=3;', ''' unsigned defer1287=groups;
 extern bool short1287(void *);
 unsigned next_offer=3;''')
    s=once(s,'  if(resident->offer_map && g>=next_offer','  if(defer1287==groups && resident->offer_map && g>=next_offer')
    s=once(s,'  nes_cost474_groups++;','''  nes_cost474_groups++;
  if(resident->offer_map && !direct1275 && !s->counts[3] && g && next_offer==g+3 && short1287(resident->ctx))
   defer1287=g;
  if(defer1287!=groups){
   unsigned base=(s->rows[first[g]]>>3)*33;
   for(unsigned x=0;x<33;x++){
    unsigned id=s->maps[base+x]&16383;
    if(id>=s->ntiles)return fail(p,6);
    uint16_t idx;memcpy(&idx,p->hdma+id*2,2);
    if(idx)continue;
    if(!tile(s,id,1))return fail(p,6);
    struct nes_plan191 q=nes_identity_plan;q.generation=s->generation;q.tag=s->physical[id];
    unsigned slot=nes_resident211_slot(resident,p,id|UINT64_C(0x3fdad91b48900000),&q);
    if(slot>=1024)return fail(p,7);
    idx=slot;memcpy(p->hdma+id*2,&idx,2);
   }
   goto row549_done;
  }''')
    s=once(s,' if(resident->finish_obj &&',''' if(defer1287!=groups){
  for(unsigned g=defer1287;g<groups;g++){
   unsigned base=(s->rows[first[g]]>>3)*33,col=column225(s->raster[first[g]]);
   for(unsigned x=0;x<33;x++){
    unsigned cell=s->maps[base+x],c=(col+x)&63;
    uint16_t slot;memcpy(&slot,p->hdma+2*(cell&16383),2);
    map_word185(p,((c/32)*1024+g*32+c%32)*2,slot|((bank[g]*4+(cell>>14))<<10)|0x2000);
   }
  }
  goto tables1287;
 }
done1287:
 if(resident->finish_obj &&''')
    f.write_text(s)
    f=src/'nes_native_sink165.h'
    f.write_text(once(f.read_text(),'uint8_t map_next,left1286;', 'uint8_t map_next,left1286,hold1287;'))
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),'s->left1286=0;', 's->left1286=0;s->hold1287=0;')
    s=once(s,'  bool adjacent=pair && count==3;', '''  if(!s->map_next && early==1 && count<3 && overlap1287(s->plan->ctx) && first<32 && !s->plan->sent &&
     s->plan->bank_history==2 && !s->hold1287 && ((mask>>32)&63)==63){
   s->hold1287=1;
   return true;
  }
  bool adjacent=pair && count==3;''')
    f.write_text(s)
    if trial in ('joined','paired','prefix'):
        f=src/'nes_native_runtime165.c'
        s=once(f.read_text(),'p->sink->map_next && p->buffer[4]==0x82','(p->sink->map_next || p->sink->hold1287) && p->buffer[4]==0x82')
        f.write_text(s)
    if trial=='paired':
        # Same table and byte order. Odd counts enter at the second byte.
        f=src/'crc.S'
        s=f.read_text()
        a=s.index('blockloop:')
        b=s.index('        subs',a)
        step=s[s.index('        ldrb',a):b]
        s=s[:a]+'''        cbz r2,done1287
        lsrs r2,r2,#1
        bcc blockloop
        adds r2,r2,#1
        b odd1287
blockloop:
'''+step+'odd1287:\n'+step+s[b:]
        f.write_text(once(s,'        bne     blockloop             // loop while length > 0','        bne     blockloop\ndone1287:'))
    if trial=='prefix':
        f=src/'nes_planner211.c'
        s=once(f.read_text(),'  for(unsigned g=defer1287;g<groups;g++){','''  /* The original prefix remained immutable while we selected slots.
   * Recheck real producer/queue credit before issuing this one map head. */
  if(!resident->offer_map(resident->ctx,false))return fail(p,7);
  for(unsigned g=defer1287;g<groups;g++){''')
        f.write_text(s)
        f=src/'nes_native_runtime165.c'
        s=once(f.read_text(),'return (s->sink.hold1287 || s->sink.map_next) && s->sink.map_next<32 && !s->sink.map_pair683 &&','return s->sink.hold1287 && !s->sink.map_next &&')
        f.write_text(s)
        f=src/'nes_native165.c'
        s=once(f.read_text(),'''   while(len--){
    unsigned v=b[i]|(b[i+1]<<8);i+=2;
    if(v>>16)return fail(s,36);
    dst[at++]=(uint16_t)v;
   }''','''   memcpy(dst+at,b+i,2*len);at+=len;i+=2*len;''')
        f.write_text(s)

if __name__=='__main__':make(*sys.argv[1:3])
