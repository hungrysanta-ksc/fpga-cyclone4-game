/* SPDX-License-Identifier: MIT
 * Differential test. Exercise reuse, stale pages, collisions, vacant
 * slots, eviction and repeated exact keys on the same caller contract. */
#include <stdio.h>
#include <assert.h>
#include "resident_host.inc"
const struct nes_plan191 nes_identity_plan={
 .mask=255,.row={0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7}
};
uint8_t nes_board_id;
static struct nes_native_video165 video;
static struct nes_resident211 r;
static struct nes_native165 cap;
static unsigned written;
static void record(unsigned n){assert(fwrite(&n,sizeof n,1,stdout)==1);}
static bool accept(void *ctx,unsigned bank,const struct nes_plan191 *q){
 assert(bank==r.target && (!r.displayed || bank!=r.active));
 assert(q->generation==r.generation);
 record((q->kind<<24)|(q->mask<<16)|q->tag);record(q->slot|(bank<<16));
 ++written;
 return true;
}
static unsigned allocate(uint64_t key,struct nes_plan191 q,bool ordinary_bg){
 unsigned slot=nes_resident211_slot(&r,&video,key,&q
#ifdef NEW_SLOT
 ,ordinary_bg
#endif
 );
 assert(slot!=UINT16_MAX);
 record(slot);
 return slot;
}
int main(void){
 static const uint8_t boards[]={0x80,0x86,0x88,0x9f,0xa0,0xa7,0xb0};
 static const unsigned changes[]={0,767,0,512+1,256+23,0,255,0,0,0};
 for(unsigned b=0;b<sizeof boards;b++){
  nes_board_id=boards[b];
  nes_resident211_reset(&r);
  for(unsigned g=1;g<=96;g++){
   memset(&cap,0,sizeof cap);memset(&video,0,sizeof video);
   cap.ntiles=192;cap.counts[5]=32;
   cap.dirty_chr=changes[g%10];cap.counts[3]=(g%9==0);
   unsigned page=((g/4)*127)&4095;
   for(unsigned i=0;i<cap.ntiles;i++){
    cap.usage[i>>2]|=1u<<(2*(i&3));
    cap.physical[i]=(i*257u+page)&16383;
   }
   written=0;
   assert(nes_resident211_begin(&r,1+g/59,1+cap.dirty_chr,g,accept,NULL));
   struct nes_plan191 q=nes_identity_plan;q.generation=g;q.kind=2;
   assert(!allocate(0,q,false));
   bool direct=nes_project1275(&cap,&video,&r);
   record(direct);
   if(!direct)for(unsigned i=0;i<cap.ntiles;i++){
    uint16_t tmp;memcpy(&tmp,video.hdma+i*2,2);
    if(tmp)continue;
    q=nes_identity_plan;q.generation=g;q.tag=cap.physical[i];
    uint64_t key=UINT64_C(0x3fdad91b48900000)|i;
    if(cap.counts[3] && i%3==0){q.alt_valid=1;key|=UINT64_C(1)<<63;}
    unsigned slot=allocate(key,q,!cap.counts[3] && r.serial>2);
    if(cap.counts[3])assert(slot==allocate(key,q,false));
   }
   for(unsigned i=0;i<90;i++){
    q=nes_identity_plan;q.kind=1;q.tag=cap.physical[i];q.mask=255-i;q.generation=g;
    unsigned slot=allocate(i|(q.mask<<14),q,false);
    assert(slot==allocate(i|(q.mask<<14),q,false));
   }
   record(r.hits);record(r.writes);
   assert(written==r.writes);
   assert(nes_resident211_prepare(&r,(g%3 ? UINT64_C(0xffffff000000ff):UINT64_C(255))));
   assert(nes_resident211_commit(&r,r.serial,g,r.target,true));
   assert(fwrite(r.resident,1,sizeof r.resident,stdout)==sizeof r.resident);
   assert(fwrite(r.bg,1,sizeof r.bg,stdout)==sizeof r.bg);
   assert(fwrite(r.obj,1,sizeof r.obj,stdout)==sizeof r.obj);
   if(g==32){
    nes_resident211_abort(&r);
    assert(!nes_resident211_begin(&r,1,1,g+1,accept,NULL));
    nes_resident211_reset(&r);
   }
  }
 }
 return 0;
}
