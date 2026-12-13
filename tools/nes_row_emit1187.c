/* SPDX-License-Identifier: MIT
 * Measured Cortex-M4 sender. io259 is the exchange boundary. Histories change
 * only on final display ACK. The first two displays use the full receiver.
 */
#include "nes_delta231.h"
#include <string.h>
extern struct nes_native_video165 video285;
extern struct nes_resident211 resident285;
extern unsigned io259(unsigned char *,unsigned);
static unsigned char history[2][4096], visited[512], packet[259];
static unsigned char valid[2];
static unsigned n, ordinal, failed, generation;
void cancel1187(void){valid[0]=valid[1]=0;n=ordinal=0;failed=1;}
void begin1187(unsigned g){
    generation=g;n=ordinal=failed=0;
    memset(visited,0,sizeof visited);
}
static void send1187(unsigned close){
    unsigned bytes=n*3;
    memset(packet,0,17);
    packet[0]=0xe1;packet[1]=0x3a;packet[9]=generation;packet[10]=generation>>8;
    packet[11]=ordinal;packet[12]=ordinal>>8;packet[13]=bytes;packet[16]=close;
    unsigned crc=65535;
    for(unsigned i=0;i<17+bytes;i++){
        crc^=(unsigned)packet[i]<<8;
        for(unsigned j=0;j<8;j++)crc=((crc<<1)^((crc&32768)?0x1021:0))&65535;
    }
    packet[17+bytes]=crc>>8;packet[18+bytes]=crc;
    if(!io259(packet,19+bytes))failed=1;
    ordinal+=n;n=0;
}
static void change(unsigned at,unsigned v){
    if(failed)return;
    if(ordinal+n>=128){failed=1;return;}
    unsigned pos=17+3*n;
    packet[pos]=at;packet[pos+1]=at>>8;packet[pos+2]=v;
    if(++n==80)send1187(0);
}
void slot1187(unsigned at,unsigned word){
    unsigned bank=resident285.target;
    if(!valid[bank] || !valid[1-bank])return;
    for(unsigned lane=0;lane<2;lane++,at++,word>>=8){
        visited[at/8]|=1u<<(at%8);
        if(history[bank][at]!=(unsigned char)word)change(at,word&255);
    }
}
#ifdef NES_ROW_CARRY1188
extern struct nes_dirty231 dirty285;
/* map_word185 marks the 16B group in both banks on a slot-time change.
 * Final display ACK clears just the published bank. Unmarked groups in the
 * inactive bank therefore already match the last displayed map. */
static void inherited1188(unsigned bank){
    for(unsigned page=0;page<32;page++){
        unsigned groups=dirty285.stale[bank][page];
        while(groups){
            unsigned start=page*128+16*__builtin_ctz(groups);
            groups&=groups-1;
            for(unsigned part=start;part<start+16;part+=8){
                unsigned hidden=255u^visited[part/8];
                while(hidden){
                    unsigned addr=part+__builtin_ctz(hidden);
                    hidden&=hidden-1;
                    unsigned value=history[1-bank][addr];
                    if(value!=history[bank][addr])change(addr,value);
                }
            }
        }
    }
}
#endif
unsigned seal1187(void){
    unsigned b=resident285.target;
    if(!valid[0] || !valid[1])return 2;
#ifdef NES_ROW_CARRY1188
    inherited1188(b);
#else
    for(unsigned addr=0;addr<4096;addr++){
        if(visited[addr/8]&(1u<<(addr%8)))continue;
        if(history[1-b][addr]!=history[b][addr])change(addr,history[1-b][addr]);
    }
#endif
    if(!failed)send1187(1);
    return !failed;
}
void ack1187(void){
    unsigned bank=resident285.target;
    memcpy(history[bank],video285.map,4096);
    valid[bank]=1;
}
