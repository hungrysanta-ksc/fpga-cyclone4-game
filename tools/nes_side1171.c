/* SPDX-License-Identifier: MIT
 * Diagnostic packet preparation from captured video metadata. Require
 * equality of every retained byte before using the compact path. */
#include <stdint.h>
#include <string.h>
static int different(const uint8_t *a,const uint8_t *b,unsigned n){
    while(n>=4){
        uint32_t x,y;
        __builtin_memcpy(&x,a,4);
        __builtin_memcpy(&y,b,4);
        if(x!=y)return 1;
        a+=4;b+=4;n-=4;
    }
    return n && memcmp(a,b,n);
}
unsigned pack1171(uint8_t *out,const uint8_t *previous,const uint8_t *next,unsigned serial){
    if(different(previous,next,512) || different(previous+512+112,next+512+112,432) ||
       memcmp(previous+1077,next+1077,3) || different(previous+1080,next+1080,1096) ||
       previous[2176]!=next[2176])return 0;
    memcpy(out,next+512,112);
    out[112]=serial;out[113]=serial>>8;out[114]=0;out[115]=0;
    memcpy(out+116,next+1056,21);
    return 1;
}
