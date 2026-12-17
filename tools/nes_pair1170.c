/* SPDX-License-Identifier: MIT
 * Diagnostic two-frame driver. Only commit resident state after the SNES
 * display ACK. On cancellation discard the speculative index, wait for a
 * drained port and a new run, then force two full-bank updates.
 */
#include "nes_rows1167.c"
extern void reset285(void);
extern unsigned load285(const uint8_t *,unsigned),plan285(unsigned),commit285(void);
static unsigned recovery, pending, held, expected;

unsigned open1170(unsigned previous,unsigned words,unsigned spans){
    if(recovery || pending || !words || words>38 || !spans || spans>24)return 0;
    limit_words=words;limit_runs=spans;
    return start1167(37,previous);
}
unsigned seal1170(void){
    if(recovery || pending || !finish1168(1) ||
       !nes_resident211_prepare(&resident285,UINT64_MAX))return 0;
    pending=generation();
    return 1;
}
unsigned cancel1170(unsigned stop){
    if(!abort1167())return 0;
    recovery=2;pending=0;held|=stop;expected=0;
    return 1;
}
unsigned reply1170(unsigned gen,unsigned status){
    if(!pending || gen!=pending || status!=1 || held){
        cancel1170(status==2);
        return 0;
    }
    if(recovery){
        if(!commit285())return 0;
        recovery--;expected=gen+1;
    }else if(!nes_resident211_commit(&resident285,resident285.serial,
                   resident285.generation,resident285.target,true))return 0;
    pending=0;
    return acknowledge1166(37);
}
unsigned route1170(const uint8_t *buf,unsigned size,unsigned drained,unsigned run){
    if(!recovery || !drained || !run || pending)return 0;
    if(recovery==2){reset285();held=0;}
    if(!load285(buf,size) || !begin285() || (expected && generation()!=expected) ||
       !plan285(4) || resident285.map_upload!=UINT64_MAX){
        cancel1170(0);
        return 0;
    }
    pending=generation();
    return pending;
}

/* Model the diagnostic display receipt using the 20-byte E0 envelope.
 * The token is the last retired window. A stale response cannot commit. */
static unsigned checksum(const uint8_t *p,unsigned n){
    uint8_t c=0;
    while(n--){
        unsigned x=c^*p++,v=x^(x<<1)^(x<<2),h=v>>8;
        c=(uint8_t)(v^h^(h<<1)^(h<<2));
    }
    return c;
}
unsigned poll1170(const uint8_t *p,unsigned token){
    if(!pending || p[1]!=0xf7 || p[19]!=checksum(p+1,18))return 0;
    if(!p[2])return 2;
    if(p[2]!=2 || p[7]!=1 || p[8]!=3 || (p[15]+256u*p[16])!=pending ||
       (p[9]+256u*p[10])!=token || p[17]!=0x65 || p[18]!=0x9a)return 0;
    return 1;
}
unsigned rearm1170(const uint8_t *p,uint8_t *tx,unsigned gen,unsigned count){
    tx[0]=0xea;tx[1]=gen;tx[2]=gen>>8;tx[3]=count>>8;tx[4]=count;
    tx[5]=checksum(tx,5);tx[6]=0xa5;
    return p[1]==0xd7 && p[2]==4 && p[19]==checksum(p+1,18);
}
