/* SPDX-License-Identifier: MIT
 * Record the slot at allocation, before scratch keys can be reused.
 * This pilot accepts a single palette epoch and a retained scroll suffix.
 * Late raster/OBJ changes must veto approval at the capture seal. */
static unsigned char assigned1172[28];
#define REMEMBER1172(i,s) do { if((i)>=28)return 0;assigned1172[i]=(s); } while(0)
#include "nes_pair1170.c"

uint8_t patch1172[137];

unsigned issue1172(const uint64_t *records,unsigned count,unsigned x,const uint8_t *previous){
    if(!accepted_objects || accepted_objects!=resident285.serial ||
       !resident285.open || count>28 || count<=objects_ready || x>=512 ||
       !previous[0] || !previous[5] || previous[20])return 0;
    unsigned char pos[8]={0};
    for(unsigned i=0;i<count;i++)pos[records[i]>>46]++;
    unsigned n=0;
    for(unsigned i=0;i<8;i++){unsigned size=pos[i];pos[i]=n;n+=size;}
    for(unsigned i=0;i<count;i++){
        uint64_t v=records[i];
        unsigned attr=v>>30;
        uint8_t *o=patch1172+4*pos[v>>46]++;
        o[0]=v>>22;o[1]=v>>13;o[2]=assigned1172[i];
        o[3]=((attr&3)<<1)|((attr&32)?0x20:0x30)|(attr&0xc0);
    }
    for(unsigned i=count;i<28;i++){
        uint8_t *o=patch1172+4*i;
        o[0]=o[2]=o[3]=0;o[1]=240;
    }
    if(resident285.serial<=2)return 0;
    unsigned serial=resident285.serial-2; /* acknowledged serial of this alternating bank */
    patch1172[112]=serial;patch1172[113]=serial>>8;
    patch1172[114]=0;patch1172[115]=0;
    memcpy(patch1172+116,previous,21);
    patch1172[117]=patch1172[122]=x;
    patch1172[118]=patch1172[123]=x>>8;
    return 1;
}
