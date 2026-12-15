/* SPDX-License-Identifier: MIT
 * Cold path only. One synchronous ARM owner, no pre-rendered packet input.
 * Reuse the expired video keys for file verification, then section 5. */
#include "fileops.h"
extern char selected_rom[];
#include "nes_checkpoint112.h"
#include "nes_menu076.h"
#include "nes_menu_return.h"

static struct recovery1244 cold1246;
static bool recovering1246;
static uint32_t next_tile1246;
struct source1246 {
 FIL file;
 uint32_t chr, end;
 uint8_t packet[244];
 struct nes_native_runtime165 *runtime;
};
static bool read1246(FIL *fp,void *dst,unsigned n){
 UINT got=0;
 return f_read(fp,dst,n,&got)==FR_OK && got==n && !nes_return_failed();
}
static bool verify1246(struct source1246 *a){
 uint8_t *buf=(uint8_t *)a->runtime->video->bg_keys;
 if(!read1246(&a->file,buf,16)||memcmp(buf,"NES\032",4)||
    !buf[4]||!buf[5]||(buf[6]&4)||(buf[7]&12))return false;
 a->chr=16u+16384u*buf[4];
 a->end=a->chr+8192u*buf[5];
 if(f_size(&a->file)!=a->end)return false;
 /* Verify a newly opened file against the session, not just its name. */
 uint32_t c=nes_menu_crc076(~0u,buf,16);
 /* The upper half of the expired BG key array is idle until planning.
  * Derive the table from the same CRC routine as the menu loader. */
 typedef uint32_t entry1246 __attribute__((may_alias));
 entry1246 *tab=(entry1246 *)(void *)(buf+4096);
 for(unsigned i=0;i<256;i++){
  uint8_t byte=i;
  tab[i]=nes_menu_crc076(0,&byte,1);
 }
 for(unsigned at=16;at<a->end;at+=4096){
  if(!guard(a->runtime)||!read1246(&a->file,buf,4096))return false;
  for(unsigned i=0;i<4096;i++)c=(c>>8)^tab[(uint8_t)(c^buf[i])];
 }
 return ~c==a->runtime->content_epoch;
}
static bool send1246(struct source1246 *a,unsigned op,unsigned section,unsigned offset,unsigned n){
 struct nes_resident211 *r=a->runtime->resident;
 uint16_t header[8]={op|(section<<8),cold1246.sequence,r->serial,r->serial>>16,
                     r->generation,offset,op==7?4:n,op==7?n:0};
 memcpy(a->packet,header,16);
 if(op==7){
  if(next_tile1246==UINT32_MAX)return false;
  uint32_t token=next_tile1246++;
  memcpy(a->packet+16,&token,4);
 }
 return packet1244(&cold1246,a->packet,(op==7?20:16)+n);
}
static bool pattern1246(struct source1246 *a,unsigned tag,uint8_t buf[16]){
 uint32_t at=a->chr+tag*16;
 return at+16<=a->end && f_lseek(&a->file,at)==FR_OK && read1246(&a->file,buf,16);
}
static bool tile1246(void *ctx,unsigned bank,const struct nes_plan191 *q){
 struct source1246 *a=ctx;
 struct nes_resident211 *r=a->runtime->resident;
 unsigned k=q->kind==1,n=k?32:16;
 if(q->generation!=r->generation||bank!=r->target||q->kind>2||
    q->slot>=(k?128:1024))return false;
 uint8_t *data=a->packet+20,src[16],alt[16];
 memset(data,0,n);
 if(q->kind!=2){
  if(!pattern1246(a,q->tag,src))return false;
  for(unsigned y=0;y<8;y++)if(q->mask&(1u<<y)){
   unsigned lo=q->row[2*y],hi=q->row[2*y+1];
   if(lo>=8||hi>=8)return false;
   bool other=q->alt_valid&(1u<<y);
   if(other&&!pattern1246(a,q->alt[y],alt))return false;
   data[y*2]=(other?alt:src)[lo];data[y*2+1]=src[8+hi];
  }
 }
 return send1246(a,7,k,n*q->slot,n);
}
static bool frame1246(struct source1246 *a){
 struct nes_native_runtime165 *s=a->runtime;
 struct nes_native_video165 *v=s->video;
 struct nes_resident211 *r=s->resident;
 /* Reallocate every slot. Retain only the checked bank/serial, not keys,
  * old map bytes or dirty flags from the lost direct session. */
 nes_resident211_reset(r);
 r->serial=cold1246.serial;r->active=cold1246.bank;r->displayed=r->serial!=0;
 if(!nes_resident211_begin(r,s->content_epoch,1,s->receiver->generation,tile1246,a))return false;
 uint32_t start[]={0x4891u|(r->target<<16),cold1246.serial,r->epoch};
 memcpy(a->packet+16,start,sizeof start);
 if(!send1246(a,1,0,0,sizeof start))return false;
 /* A new slot assignment must force a complete map rebuild too. */
 r->displayed=false;
 if(!nes_native_video211_plan(s->receiver,s->palette,v,r)||!v->valid||
    !v->hdma_size||v->hdma_size>1121||v->patch_count>7||v->scroll_issued)return false;
 for(unsigned i=0;i<144;i++)if(r->used[i]&~r->dirty[i])return false;
 uint8_t *table=(uint8_t *)v->bg_keys+4096;
 unsigned len=v->hdma_size;
 memcpy(table,v->hdma,len);
 if(v->patch_count){
  memset(table+len,0,1121-len);len=1121;
  if(v->patch_count<=2){
   for(unsigned p=0;p<3;p++)for(unsigned y=0;y<v->patch_count;y++)
    for(unsigned t=0;t<32;t++,len+=2)memcpy(table+len,v->patch.chr+t*64+p*16+y*2,2);
  }else{memcpy(table+len,v->patch.chr,2048);len+=2048;}
  memcpy(table+len,v->patch.mode,162);memcpy(table+len+162,v->patch.enable,81);
  memcpy(table+len+243,v->patch.size,6);len+=249;
 }
 const uint8_t *data[]={v->map,v->cgram,v->oam,table};
 uint16_t tail[]={16*v->bg_count,32*v->obj_count,4096,512,544,len,
                  v->hofs[0],v->vofs[0],4192,v->display_mask,0x4891,v->patch_count};
 for(unsigned k=2;k<6;k++)for(unsigned at=0;at<tail[k];){
  unsigned n=tail[k]-at;
  if(n>192)n=192;
  memcpy(a->packet+16,data[k-2]+at,n);
  if(!send1246(a,2,k,at,n))return false;
  at+=n;
 }
 memcpy(a->packet+16,tail,24);memcpy(a->packet+40,r->used,144);
 return send1246(a,3,0,0,168)&&nes_resident211_commit(r,r->serial,r->generation,r->target,true);
}
static bool rebuild1246(struct nes_native_runtime165 *s){
 struct source1246 a;
 a.runtime=s;
 bool ok=false;
 if(!s->receiver->counts[0]||!nes_return_checkpoint_enter112())return fail(s,NES_RUNTIME165_DISPLAY);
 if(f_open(&a.file,selected_rom,FA_READ)==FR_OK){
  ok=verify1246(&a)&&frame1246(&a);
  if(f_close(&a.file)!=FR_OK)ok=false;
 }
 nes_return_checkpoint_leave112();
 if(!ok||nes_return_failed())return fail(s,NES_RUNTIME165_DISPLAY);
 s->frames++;s->generation=s->video->generation;
 s->sink.displayed=true;s->sink.last_generation=s->generation;
 nes_native165_consumed(s->receiver);
 return true;
}
static bool stop1246(struct nes_native_runtime165 *s){
 struct nes_sink_window184 *w=&s->transport;
 /* status_flags is assigned only after the E0 marker and CRC checks. */
 if(recovering1246||w->error!=4||(w->status_flags!=0x10&&w->status_flags!=0x20)||
    (s->result&&s->result!=NES_RUNTIME165_DISPLAY))return fail(s,NES_RUNTIME165_DISPLAY);
 s->result=0;
 if(!restart1244(&cold1246,transfer,guard,s,8192))return fail(s,NES_RUNTIME165_DISPLAY);
 recovering1246=true;next_tile1246=0;
 issue1229=(struct issue1229){0};
 nes_native165_reset(s->receiver);
 nes_resident211_reset(s->resident);
 memset(s->video,0,sizeof *s->video);
 memset(&s->sink,0,sizeof s->sink);
 memset(&s->plan,0,sizeof s->plan);
 s->prefetch_left=0;
 return true;
}
