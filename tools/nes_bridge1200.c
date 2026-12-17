/* SPDX-License-Identifier: MIT */
#include "nes_native165.h"
#include "input_layout1200.h"
#include <string.h>
extern struct nes_native165 input285;
extern unsigned begin285(void),plan285(unsigned),seal1187(void),commit285(void);
extern void begin1187(unsigned),ack1187(void);

/* Probe adapter between the production receiver and the narrow-tag planner.
 * The live committed instance is consumed only after this call returns. */
unsigned output1200(struct live_input *s, unsigned packet_generation){
 struct nes_native165 *d=&input285;
 if(s->state!=NES_NATIVE165_COMMITTED || s->wide || s->ntiles>512 ||
    s->counts[0]>1056 || s->counts[2]>128 || s->counts[3]>128)return 0;
 if(!commit285())return 0;
 ack1187();
 memcpy(d->counts,s->counts,sizeof d->counts);
 memcpy(d->rows,s->rows,sizeof d->rows);
 memcpy(d->palette,s->palette,sizeof d->palette);
 memcpy(d->raster,s->raster,sizeof d->raster);
 memcpy(d->raw_pixels,s->raw_pixels,sizeof d->raw_pixels);
 d->generation=s->generation;d->patch_count=s->patch_count;d->ntiles=s->ntiles;
 for(unsigned i=0;i<s->ntiles;i++){
  unsigned tag=s->physical[i],j=i;
  if(tag>=8192)return 0;
  while(j && d->tiles[j-1].tag>tag){d->tiles[j]=d->tiles[j-1];j--;}
  d->tiles[j].tag=tag;d->tiles[j].kind=(s->usage[i/4]>>((i%4)*2))&3;
 }
 for(unsigned i=0;i<s->counts[0];i++){
  unsigned w=s->maps[i],slot=w&16383;if(slot>=s->ntiles)return 0;
  d->maps[i]=(w>>14<<13)|s->physical[slot];
 }
 for(unsigned i=0;i<s->counts[2];i++){
  uint64_t w=s->objects[i];unsigned slot=w&8191;if(slot>=s->ntiles)return 0;
  d->objects[i]=(w&~UINT64_C(8191))|s->physical[slot];
 }
 for(unsigned i=0;i<s->counts[3];i++){
  unsigned w=s->exceptions[i],slot=w>>19;if(slot>=s->ntiles)return 0;
  d->exceptions[i]=(w&0x7ffff)|((unsigned)s->physical[slot]<<19);
 }
 d->state=NES_NATIVE165_COMMITTED;
 if(!begin285())return 0;
 begin1187(packet_generation);
#ifdef NES_RECOVERY1200
 if(!plan285(NES_NATIVE165_COMMITTED))return 0;
 unsigned result=seal1187();
 if(result!=1 && result!=2)return 0;
 s->state=NES_NATIVE165_IDLE;
 return result;
#else
 if(!plan285(NES_NATIVE165_COMMITTED) || seal1187()!=1)return 0;
 s->state=NES_NATIVE165_IDLE;
 return 1;
#endif
}
