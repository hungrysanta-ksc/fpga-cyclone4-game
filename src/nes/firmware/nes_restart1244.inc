/* SPDX-License-Identifier: MIT */
/* Extension of nes_sink_window184.c for the diagnostic recovery image.
 * The caller keeps the old window poisoned until an empty E0 is confirmed. */
struct recovery1244 {
 struct nes_sink_window184 window;
 uint32_t serial, previous[2];
 uint16_t generation, sequence, coverage[6];
 uint8_t bank;
};
static uint16_t get16_1244(const uint8_t *p){return p[0]|(uint16_t)p[1]<<8;}
static uint32_t get32_1244(const uint8_t *p){return get16_1244(p)|(uint32_t)get16_1244(p+2)<<16;}

bool restart1244(struct recovery1244 *s, nes_window184_transfer fn,
                 bool (*guard)(void *),void *context,unsigned limit){
 if(!s||!fn||!guard||!limit||limit>65536)return false;
 memset(s,0,sizeof(*s));
 struct nes_sink_window184 *w=&s->window;
 w->transfer=fn;w->guard=guard;w->ctx=context;w->poll_limit=limit;
 uint8_t tx[20]={0xe0},rx[20];
 bool requested=false;
 for(unsigned i=0;i<limit;i++){
  if(!io(w,tx,rx,sizeof tx))return false;
  uint8_t crc=0;
  for(unsigned j=1;j<=18;j++)crc=crc8(crc,rx[j]);
  if(rx[1]!=0xf7||rx[19]!=crc)return fail(w,4);
  for(unsigned j=3;j<=18;j++)if(rx[j])return fail(w,5);
  if(rx[2]==0 && requested){
   w->initialized=true;
   return true;
  }
  if(rx[2]==0x10&&!requested&&!tx[18])continue;
  if(rx[2]==0x20&&!requested){
   if(tx[18]){requested=true;tx[18]=tx[19]=0;}
   else {tx[18]=0xa5;tx[19]=0x5a;}
  }else if(rx[2]!=0x30||!requested)return fail(w,4);
 }
 return fail(w,7);
}

/* Single outstanding packet during recovery. A bad receipt or cancellation
 * is terminal for this session. Only a SEAL ACK establishes history. */
bool packet1244(struct recovery1244 *s,const uint8_t *record,unsigned n){
 if(!s||!record)return false;
 struct nes_sink_window184 *w=&s->window;
 if(!w->initialized||w->error||n<16||n>256)return fail(w,1);
 uint8_t p[256],ack[12];
 memcpy(p,record,n);
 unsigned op=p[0],k=p[1],at=get16_1244(p+10),size=get16_1244(p+12);
 uint16_t gen=get16_1244(p+8);
 uint32_t id=get32_1244(p+4);
 if(!id||id!=s->serial+1||get16_1244(p+2)!=s->sequence||size>240)return fail(w,1);
 if(n!=16+size && op!=7)return fail(w,1);
 if(!s->sequence){
  if(op!=1||size!=12||p[18]>1||get32_1244(p+20)!=s->serial||
     (s->serial && p[18]==s->bank))return fail(w,1);
  s->bank=p[18];s->generation=gen;
  memset(s->coverage,0,sizeof s->coverage);
 }else if(gen!=s->generation||op==1)return fail(w,1);
 if(op==7){
  unsigned len=get16_1244(p+14);
  if(k>1||size!=4||!len||len>224||n!=20+len||((len|at)&(k?31:15)))return fail(w,1);
  /* Descending move allows the header and pixels to share the stack page. */
  for(unsigned i=len;i;i--)p[31+i]=p[19+i];
  p[12]=16+len;
  p[20]=1;p[21]=k;p[22]=len;p[23]=0;
  memcpy(p+24,p+10,2);memcpy(p+26,p+8,2);memcpy(p+28,p+16,4);
  n+=12;size=len;
 }else if(op==9){
  if(k!=4||size!=116||!s->previous[s->bank])return fail(w,1);
  memcpy(p+128,&s->previous[s->bank],4);
 }else if(op==3){
  if(size!=168)return fail(w,1);
  if(id<=2)for(unsigned j=0;j<6;j++)
   if(!s->coverage[j]||get16_1244(p+16+2*j)!=s->coverage[j])return fail(w,1);
 }else if(op!=1&&op!=2&&op!=4&&op!=5)return fail(w,1);
 if(id<=2&&op!=1&&op!=3){
  if(k>=6||at!=s->coverage[k]||!size||at+size>4096||
     (k<2?op!=7:op!=2))return fail(w,1);
  s->coverage[k]+=size;
 }
 if(!send(w,p,n))return false;
 /* The first BEGIN can arrive before the receiver's first poll. Even a
  * mismatch at the last WRAM byte must have time for both cold passes.
  * 8192 * 20 bytes at 2.625 MHz gives 499 ms of wire time alone.
  * Keep STOP/guard and CRC checks active on every exchange. */
 unsigned limit=w->poll_limit;
 if(id==1 && op==1 && limit<8192)w->poll_limit=8192;
 bool ok=nes_window184_drain(w,ack);
 w->poll_limit=limit;
 if(!ok)return false;
 if(op==3){
  s->previous[s->bank]=id;s->serial=id;s->sequence=0;
 }else s->sequence++;
 return true;
}
