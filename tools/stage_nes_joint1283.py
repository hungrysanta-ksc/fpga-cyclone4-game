# SPDX-License-Identifier: MIT
"""Gate the compact pair by outstanding contiguous map work."""
import sys
from unittest.mock import patch
import stage_nes_joint1282 as prev
from stage_nes_joint1278 import once

ROOT=prev.ROOT.with_name('nes-window1283')
# Explicit ablations of the same 1282 paced build.
TRIALS={
    'dense':'',
    'normal':'original',
    'lookup':'lookup original',
    'lookpace':'lookup',
    'runs':'lookup runs original',
    'prefix':'prefix',
    'fast':'prefix lookup original',
    'scan':'prefix lookup runs',
    'span':'prefix lookup runs span',
    'batch':'prefix lookup runs batch',
    'group':'prefix lookup runs span batch',
    'wide':'prefix lookup runs span batch wide',
    'fifo':'prefix lookup runs column',
    'compact':'prefix lookup runs batch wide column',
    'serial':'prefix lookup column',
    'room':'prefix lookup runs room',
    'reserve':'prefix room',
    'head':'prefix lookup runs batch wide room',
    'literal':'prefix lookup runs room literal',
    'prime':'prefix lookup runs room literal',
}

def make(trial,mode):
    features=TRIALS[trial].split()
    with patch.object(prev,'ROOT',ROOT/trial):
        prev.make('paced',mode)
    src=ROOT/trial/'paced/merge/B03'/mode/'link/src'
    f=src/'nes_plan_service200.c'
    s=once(f.read_text(),'static bool bg675(','''#include "nes_native_runtime165.h"
/* This is just a scheduling hint. A short or fragmented page should
 * take producer credit now. map527 still owns the definitive mask. */
static bool long_page1283(const struct nes_plan200 *p){
 const struct nes_native_runtime165 *r=p->ctx;
 uint32_t page=(uint32_t)((r->resident->map_stale[r->resident->target]|r->video->map_dirty)>>32);
 return (page&0xffffff)==0xffffff;
}
static bool bg675(''')
    s=once(s,'p->window->last[1]!=2))return flush(p);',
           'p->window->last[1]!=2 || !long_page1283(p)))return flush(p);')
    if 'prefix' in features:
        s=once(s,'(page&0xffffff)==0xffffff','(page&7)==7')
    f.write_text(s)
    if 'lookup' in features:
        # Exceptions already interned are BG. At this point there are no OBJ
        # entries yet. Repeated BG hits need no packed usage read-modify-write.
        f=src/'nes_native165.c'
        s=once(f.read_text(),'''   int id=intern(s,v&16383,1);if(id<0)return false;
   s->maps[i]=(v&0xc000)|id;''','''   unsigned tag=v&16383, h=(tag*UINT32_C(0x9e3779b1))>>22;
   unsigned id;
   for(;;h=(h+1)&1023){
    id=s->directory[h];
    if(!id){
     id=s->ntiles;
     if(id>=512)return false;
     s->ntiles=id+1;
     s->directory[h]=id+1;
     s->physical[id]=tag;
     s->usage[id>>2]|=1u<<((id&3)*2);
     break;
    }
    if(s->physical[--id]==tag)break;
   }
   s->maps[i]=(v&0xc000)|id;''')
        if 'runs' in features:
            s=once(s,'   s->maps[i]=(v&0xc000)|id;', '''   unsigned cell=(v&0xc000)|id;
   s->maps[i]=cell;
   while(i+1<s->counts[0] && s->maps[i+1]==v)s->maps[++i]=cell;''')
        f.write_text(s)
    if 'original' in features:
        f=src/'nes_native_runtime165.c'
        f.write_text((prev.PREV/'B03'/mode/'link/src'/f.name).read_text())
    if 'span' in features:
        # Only a complete target-bank hit reaches this path. At most two
        # linear spans for 33 words across the circular 64-column map.
        f=src/'nes_planner211.c'
        s=f.read_text()
        start=s.index('   for(unsigned i=0;i<33;i++){',s.index('  if(direct1275){'))
        end=s.index('   goto row549_done;',start)
        body=s[start:end]
        assert body.count('map_word185')==1
        s=s[:start]+'''   unsigned i=0;
   while(i<33){
    unsigned col=(col1275+i)&63, page=col>>5, x=col&31;
    unsigned stop=i+32-x;
    if(stop>33)stop=33;
    unsigned row=page*32+g;
    uint8_t *out=p->map+64*row;
    uint32_t changes=0;
    for(;i<stop;i++,x++){
     unsigned cell=s->maps[base1275+i],tag=cell&16383u;
     if(tag>=s->ntiles)return fail(p,6);
     uint16_t slot;
     memcpy(&slot,(uint8_t *)p->bg_keys+2*tag,2);
     if(!slot)return fail(p,6);
     unsigned mask=1u<<(slot&7);
     uint8_t *used=resident->used+(slot>>3);
     if(!(*used&mask)){
      *used|=mask;
      resident->hits++;
      if(p->bg_count<=slot)p->bg_count=slot+1;
     }
     uint16_t old,word=0x2000|((cell>>14)<<10)|slot;
     memcpy(&old,out+2*x,2);
     if(old!=word){
      memcpy(out+2*x,&word,2);
      changes|=1u<<x;
     }
    }
    if(changes){
     if(page && g<24)nes_changes1278|=changes;
     p->map_dirty|=UINT64_C(1)<<row;
    }
   }
'''+s[end:]
        f.write_text(s)
    if 'batch' in features:
        # No queued map at the BG threshold. Let append own the 15-record
        # or 240B limit; an OBJ boundary retains the previous flush.
        f=src/'nes_plan_service200.c'
        s=once(f.read_text(),'((p->count==8 && q->kind==0) ||',
                '((p->count==8 && q->kind==0 && p->sink->map_next) ||')
        if 'wide' in features:
            s=once(s,'if(bg675(p) && (nes_board_id', 'if(bg675(p) && (p->sink->map_next || nes_board_id!=0x95) && (nes_board_id')
        f.write_text(s)
    if 'column' in features:
        f=src/'nes_sink_window184.h'
        f.write_text(once(f.read_text(),'uint8_t status_flags,ack_status;',
            'uint8_t status_flags,ack_status; bool column1283;'))
        f=src/'nes_sink_window184.c'
        s=once(f.read_text(),' s->sent++;s->ever_sent=true;', ''' if(p[0]==1)s->column1283=false;
 if(p[0]==10)s->column1283=true;
 s->sent++;s->ever_sent=true;''')
        # The queue checks each OAM receipt even if SEAL has already
        # been enqueued. Never let BEGIN, bulk data, or EA pass this fence.
        s=once(s,'(p[0]!=3 || s->last[1]!=5)', '''(p[0]!=3 || (s->last[1]!=5 &&
    !(s->column1283 && s->last[0]==9 && s->last[1]==4 && !memcmp(s->last+4,p+4,6))))''')
        f.write_text(s)
    if 'room' in features:
        # At least two confirmed credits: use one behind OAM and keep one
        # in reserve. No extra probe, guessed retirement, or OAM ACK synthesis.
        f=src/'nes_sink_window184.c'
        s=once(f.read_text(),'(p[0]!=3 || s->last[1]!=5)', '''(p[0]!=3 || (s->last[1]!=5 &&
    !(s->last[0]==9 && s->last[1]==4 && (uint16_t)(s->sent-s->retired)<=2 &&
      !memcmp(s->last+4,p+4,6))))''')
        f.write_text(s)
    if 'literal' in features:
        f=src/'nes_native165.c'
        s=once(f.read_text(),' for(unsigned pos=0;pos<n;){',''' /* Entire runs of 6-byte legacy map words. No mapping, directory
  * writes, or D2 before the original envelope CRC. On a mixed block
  * leave the first non-matching record to the original checked parser. */
 unsigned pos=0;
 if(!s->wide && !s->next_kind && s->state==NES_NATIVE165_RECEIVING &&
    n>=6 && p[0]<5 && s->at[0]<s->counts[0]){
  unsigned start=s->at[0],count=0;
  while(n-pos>=6 && start+count<s->counts[0]){
   unsigned id=p[pos]*256u+p[pos+1],gen=p[pos+2]*256u+p[pos+3];
   if(id!=start+count || gen!=s->generation)break;
   s->maps[start+count]=p[pos+4]*256u+p[pos+5];
   count++;pos+=6;
  }
  if(count){
   s->at[0]+=count;s->records+=count;
   nes_trace166_record(s,0,s->generation,start+count-1,s->maps[start+count-1]);
  }
 }
 for(;pos<n;){''')
        f.write_text(s)
    if trial=='prime':
        # If the first map has not been enqueued, use the existing
        # three-row flush instead of stalling on a one-tile request.
        f=src/'nes_plan_service200.c'
        s=once(f.read_text(),'  if(!p->early)return nes_plan549_first(p);','''  if(!p->early && p->bank_history==2 && !p->sent && !p->sink->map_next &&
     p->count<8)return true;
  if(!p->early)return nes_plan549_first(p);''')
        f.write_text(s)

if __name__=='__main__':
    for mode in sys.argv[2:]:make(sys.argv[1],mode)
