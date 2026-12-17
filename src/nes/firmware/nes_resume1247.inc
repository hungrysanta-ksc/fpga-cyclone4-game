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
/* SPDX-License-Identifier: MIT
 * Cold ROM session. Slot keys expire after planning. Keep only verified
 * source tiles across the two complete ACKs. No ROM-sized RAM mirror. */
typedef uint32_t crc1247 __attribute__((may_alias));
static uint32_t header1247;
static uint32_t crc_block1247(uint32_t c,const uint8_t *p,unsigned n,crc1247 *tab){
 while(n--)c=(c>>8)^tab[(uint8_t)(c^*p++)];
 return c;
}
static bool tile1247(void *ctx,unsigned bank,const struct nes_plan191 *q){
 struct source1246 *a=ctx;
 struct nes_resident211 *r=a->runtime->resident;
 return q->generation==r->generation && bank==r->target && q->kind<=2 &&
        q->slot<(q->kind==1?32:128);
}
static bool patterns1247(struct source1246 *a){
 struct nes_native_runtime165 *s=a->runtime;
 struct nes_resident211 *r=s->resident;
 uint8_t *base=(uint8_t *)s->video->bg_keys;
 _Static_assert(sizeof s->video->patch<=2304 && sizeof s->video->bg_keys>=8192,"cold arena");
 crc1247 *pages=(crc1247 *)(void *)(base+2304),*tab=pages+256;
 uint8_t *buf=base+4352,*tiles=base+5632;
 if(!read1246(&a->file,buf,16)||
    memcmp(buf,"NES\032",4)||!buf[4]||!buf[5]||buf[5]>16||(buf[6]&4)||(buf[7]&12))return false;
 unsigned chr=16u+16384u*buf[4],end=chr+8192u*buf[5];
 if(f_size(&a->file)!=end)return false;
 bool first=!cold1246.serial;
 uint32_t c=nes_menu_crc076(~0u,buf,16);
 if(first)header1247=c;
 else if(c!=header1247)return false;
 for(unsigned i=0;i<256;i++){
  uint8_t byte=i;
  tab[i]=nes_menu_crc076(0,&byte,1);
 }
 if(first)for(unsigned at=16;at<chr;at+=1024){
  if(!guard(s)||!read1246(&a->file,buf,1024))return false;
  c=crc_block1247(c,buf,1024,tab);
 }
 /* Group by physical page. First pass is strictly sequential. A retained
  * resident bit survives only while the exact slot key is unchanged. */
 for(unsigned page=0;page<(end-chr)/512;page++){
  bool loaded=false;
  for(unsigned i=1;i<(unsigned)r->bg_slots+r->obj_slots;i++){
   unsigned j=i<r->bg_slots?i:128+i-r->bg_slots;
   unsigned id=j<128?j:j+896;
   uint16_t tag=j<128?r->bg[j]:r->obj[j-128];
   if(tag>=(end-chr)/16)return false;
   if((tag>>5)!=page||((r->resident[0][id>>3]|r->resident[1][id>>3])&(1u<<(id&7))))continue;
   if(!loaded){
    if(!guard(s)||(!first&&f_lseek(&a->file,chr+page*512)!=FR_OK)||
       !read1246(&a->file,buf,512))return false;
    loaded=true;
   }
   memcpy(tiles+j*16,buf+(tag&31)*16,16);
  }
  if(first){
   if(!loaded&&(!guard(s)||!read1246(&a->file,buf,512)))return false;
   c=crc_block1247(c,buf,512,tab);
   pages[page]=crc_block1247(0,buf,512,tab);
  }else if(loaded&&crc_block1247(0,buf,512,tab)!=pages[page])return false;
 }
 return !first||~c==s->content_epoch;
}
static bool dense1247(struct source1246 *a){
 struct nes_native_video165 *v=a->runtime->video;
 struct nes_resident211 *r=a->runtime->resident;
 uint8_t *tiles=(uint8_t *)v->bg_keys+5632;
 for(unsigned k=0;k<2;k++){
  unsigned n=k?32:16,count=k?v->obj_count:v->bg_count;
  for(unsigned at=0;at<count;){
   unsigned start=at;
   do{
    uint8_t *data=a->packet+20+(at-start)*n,*src=tiles+16*(at+128*k);
    unsigned mask=k?r->obj[at]>>16:(at?255:0);
    memset(data,0,n);
    for(unsigned y=0;y<8;y++)if(mask&(1u<<y)){
     data[y*2]=src[y];data[y*2+1]=src[8+y];
    }
    at++;
   }while(at<count&&(at-start+1)*n<=224);
   if(!send1246(a,7,k,n*start,n*(at-start)))return false;
  }
 }
 return true;
}
static bool frame1246(struct source1246 *a){
 struct nes_native_runtime165 *s=a->runtime;
 struct nes_native_video165 *v=s->video;
 struct nes_resident211 *r=s->resident;
 if(r->serial!=cold1246.serial||(r->serial&&r->active!=cold1246.bank))return false;
 if(!nes_resident211_begin(r,s->content_epoch,1,s->receiver->generation,tile1247,a))return false;
 if(!nes_native_video211_plan(s->receiver,s->palette,v,r)||!v->valid||
    !v->hdma_size||v->hdma_size>1121||v->patch_count>2||v->scroll_issued||
    !patterns1247(a))return false;
 uint32_t start[]={0x4891u|(r->target<<16),cold1246.serial,r->epoch};
 memcpy(a->packet+16,start,sizeof start);
 if(!send1246(a,1,0,0,sizeof start))return false;
 if(!dense1247(a))return false;
 uint8_t *table=(uint8_t *)v->bg_keys+3328;
 unsigned len=v->hdma_size;
 memcpy(table,v->hdma,len);
 if(v->patch_count){
  memset(table+len,0,1121-len);len=1121;
  {
   for(unsigned p=0;p<3;p++)for(unsigned y=0;y<v->patch_count;y++)
    for(unsigned t=0;t<32;t++,len+=2)memcpy(table+len,v->patch.chr+t*64+p*16+y*2,2);
  }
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
  ok=frame1246(&a);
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
