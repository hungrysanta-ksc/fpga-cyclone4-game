// SPDX-License-Identifier: MIT
#include "nes_resident211.h"
#include "nes_plan_wire199.h"
#include "nes_trace166.h"
struct nes_trace166 nes_trace166;
#include <string.h>
uint8_t nes_board_id;
uint32_t nes_cost474_groups,nes_cost474_reused;
static struct nes_native165 frame;
static struct nes_native_video165 video;
static struct nes_resident211 resident;
static uint16_t lut[64];
uint8_t wire[32768],packet[256];
unsigned used;
uint32_t nes_cost471_transfer_stops,nes_cost471_crc_errors;
uint32_t nes_cost471_now(void){return 0;}
void block1029(unsigned a,unsigned b,unsigned c,const uint32_t *t){}
void input900(uint16_t g){}
uint8_t trace[12288];
static unsigned cursor;
static bool exchange(void *ctx,const uint8_t *tx,uint8_t *rx,unsigned n){
 if(cursor+2+2*n>sizeof trace)return false;
 if((trace[cursor]|(trace[cursor+1]<<8))!=n)return false;
 cursor+=2;
 if(memcmp(tx,trace+cursor,n))return false;
 memcpy(rx,trace+cursor+n,n);cursor+=2*n;return true;
}
void nes_trace166_record(const struct nes_native165 *s,unsigned k,unsigned g,unsigned i,uint64_t v){}
static bool write_plan(void *ctx,unsigned bank,const struct nes_plan191 *q){
 if(used+33>sizeof wire)return false;
 unsigned n=nes_plan199_encode(q,wire+used+1);
 if(!n)return false;
 wire[used]=n;used+=n+1;return true;
}
unsigned step(unsigned mode,unsigned token,unsigned length){
 if(mode==0){
  cursor=0;nes_board_id=0x8c;nes_native165_reset(&frame);nes_resident211_reset(&resident);
  memset(&video,0,sizeof video);return sizeof frame;
 }
 if(mode==1){
  if(!nes_native165_packet(&frame,token,packet,length))return 100+frame.error;
  if(frame.state==NES_NATIVE165_COMPLETE)frame.state=NES_NATIVE165_PREPARED;
  return 0;
 }
 if(mode==2){
  used=0;
  if(!nes_resident211_begin(&resident,1,1,frame.generation,write_plan,0))return 200;
  if(!nes_native_video211_plan(&frame,lut,&video,&resident))return 300+video.error;
  return 0;
 }
 if(mode==3){
  if(!nes_resident211_commit(&resident,resident.serial,frame.generation,resident.target,length))return 400;
  nes_native165_consumed(&frame);return resident.hits;
 }
 if(mode==4)return frame.ntiles;
 if(mode==5)return ((unsigned)video.map[token*2]|(video.map[token*2+1]<<8));
 if(mode==6){
  for(unsigned i=0;i<64;i++){
   if(!nes_native165_poll(&frame,exchange,0))return 100+frame.error;
   if(frame.state==NES_NATIVE165_COMPLETE&&!nes_native165_prepare(&frame,true,exchange,0))return 100+frame.error;
   if(frame.state==NES_NATIVE165_COMMITTED)return cursor==length?0:500;
  }
  return 501;
 }
 return 999;
}
