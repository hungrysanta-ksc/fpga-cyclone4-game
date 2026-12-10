/* SPDX-License-Identifier: MIT
 * One speculative transaction in the diagnostic M4 image. No writes to the
 * displayed bank. After a failed attempt discard the scratch resident index.
 */
#include "nes_live1166.c"
#ifdef NES_PAIR1170
static unsigned limit_words,limit_runs;
#define VALUES limit_words
#define RUNS limit_runs
#endif
extern struct nes_native165 input285;
extern unsigned begin285(void),calls285;
extern bool close_batch1167(void);
static unsigned pairs,values,runs,groups,objects_ready;
static struct nes_plan191 q;
static uint16_t cache_tag[256],cache_slot[256];


unsigned start1167(unsigned session,unsigned previous){
    if (!resident285.displayed || !resident285.epoch || resident285.fault ||
        resident285.open || !video285.valid || input285.generation!=resident285.generation ||
        input285.counts[0]!=29*33 || input285.generation>=65535) return 0;
    input285.generation++;
    if(!begin285())return 0;
    unsigned b=target();
    if(!(valid&(1u<<b)) || session!=epoch[b] || previous!=gen[b] ||
       previous+2u!=generation())return 0;
    pairs=values=runs=groups=objects_ready=0;
    wire1166[0]=check1166[0]=session;
    wire1166[1]=check1166[1]=previous;
    wire1166[2]=check1166[2]=generation();
    wire1166[3]=(b<<15)|VALUES;
    check1166[3]=(b<<15)|RUNS;
    memset(cache_tag,255,sizeof cache_tag);
    memset(&q,0,sizeof q);
    q.generation=input285.generation;
    q.kind=2;
    for(unsigned f=0;f<8;f++)q.alt[f]=65535;
    if(nes_resident211_slot(&resident285,&video285,0,&q)!=0)return 0;
    for(unsigned f=0;f<8;f++)q.row[f*2]=q.row[f*2+1]=f;
    return 1;
}

/* Identity rows only. No slot reuse without comparing all tag bits. */
static unsigned cells(const uint16_t *row,unsigned column,unsigned g){
    q.kind=0;q.mask=255;
    for(unsigned x=0;x<33;x++){
        unsigned cell=row[x],tag=cell&8191,h=tag&255;
        if(cell>>15)return 0;
        if(cache_tag[h]!=tag){
            q.tag=tag;
            unsigned slot=nes_resident211_slot(&resident285,&video285,
                UINT64_C(0x1fed6c8da4480000)|tag,&q);
            if(slot>=1024)return 0;
            cache_tag[h]=tag;cache_slot[h]=slot;
        }
        unsigned c=(column+x)&63,at=2*((c>>5)*1024+32*g+(c&31));
        unsigned word=0x2000|((cell>>13)<<10)|cache_slot[h];
        video285.map[at]=word;video285.map[at+1]=word>>8;
    }
    return 1;
}

unsigned row1167(const uint16_t *row,unsigned column,unsigned g){
    if(g!=groups || g>=24 || column>=64 || !resident285.open || !valid ||
       !cells(row,column,g))return 0;
    unsigned first=g*32;
    const uint16_t *old=history[target()];
    const uint8_t *src=page();
    for(unsigned i=first;i<first+32;i++){
        unsigned w=src[i*2]|((unsigned)src[i*2+1]<<8);
        if(old[i]==w)continue;
        if(pairs==VALUES)return 0;
        wire1166[4+pairs*2]=i;wire1166[5+pairs*2]=w;pairs++;
    }
    return 1;
}

/* A second traversal, bytewise from right to left. Build tags independently.
 * Reject spans crossing a row rather than splitting the canonical encoding. */
unsigned check_row1167(unsigned g){
    if(g!=groups || g>=24 || !resident285.open || !valid)return 0;
    const uint8_t *old=(const uint8_t *)history[target()],*src=page();
    unsigned i=32*(g+1),n=0,k=0,len=0;
    uint16_t words[32],tags[16];
    while(i>g*32){
        --i;
        unsigned off=2*i;
        if(src[off]!=old[off] || src[off+1]!=old[off+1]){
            if(++len>3)return 0;
            words[n++]=src[off+1]*256u+src[off];
            if(i>g*32)continue;
            if(i && (src[off-1]!=old[off-1] || src[off-2]!=old[off-2]))return 0;
        }
        if(len){
            if(k==16)return 0;
            unsigned start=i+(src[off]==old[off] && src[off+1]==old[off+1]);
            tags[k++]=len*1024+start;len=0;
        }
    }
    if(values+n>VALUES || runs+k>RUNS)return 0;
    while(k)check1166[4+runs++]=tags[--k];
    while(n)check1166[4+RUNS+values++]=words[--n];
    groups++;return 1;
}

unsigned objects1167(const uint64_t *records,unsigned count,unsigned y){
    if(!resident285.open || !valid || !count || count>128 || objects_ready || y>=224)return 0;
    q.kind=1;
    for(unsigned rank=0;rank<8;rank++)for(unsigned i=0;i<count;i++){
        uint64_t v=records[i];
        if(v>>49)return 0;
        if((v>>46)!=rank)continue;
        unsigned top=(v>>13)&511;
        q.tag=v&8191;q.mask=(v>>38)&255;
        if(top+7>y || !q.mask)return 0;
        unsigned slot=nes_resident211_slot(&resident285,&video285,q.tag|((unsigned)q.mask<<13),&q);
        if(slot>=128)return 0;
#ifdef REMEMBER1172
        REMEMBER1172(i,slot);
#endif

    }
    objects_ready=count;return 1;
}

/* Speculate unchanged final groups using the previous acknowledged source.
 * The capture monitor must match all 165 cells before making this visible. */
unsigned finish1167(void){
    if(!objects_ready || groups!=24 || pairs!=VALUES || values!=VALUES ||
       runs!=RUNS || !resident285.open || !valid)return 0;
    unsigned calls=calls285;
    for(unsigned g=24;g<29;g++)
        if(!cells(input285.maps+33*g,0,g))return 0;
    return calls==calls285 && close_batch1167();
}

/* 1168. Reserve only already resident suffix slots. A missing tile, a
 * replacement, or an extra E9 invalidates this attempt. Capture still checks
 * every copied cell at its original time, including the last group. */
static unsigned suffix_ready,accepted_objects;

unsigned suffix1168(void){
    suffix_ready=0;
    if(!resident285.open || !valid || groups || resident285.bg_slots>=1024)return 0;
    unsigned calls=calls285;
    for(unsigned g=24;g<29;g++)
        if(!cells(input285.maps+33*g,0,g) || calls!=calls285)return 0;
    suffix_ready=resident285.serial;
    return 1;
}

/* Encode identity OBJ directly in the same 8-byte format as plan199.
 * Preserve all shape checks, ordered insertion and bounded batch framing.
 * The prefix never publishes a partial batch. */
#include "order247.h"
extern uint8_t batch285[240];
extern unsigned batch_size285,batch_count285;
extern void trace259(unsigned,unsigned);
static bool emit_obj1168(void *ctx,unsigned bank,const struct nes_plan191 *p){
    (void)ctx;
    if(bank!=resident285.target || p->generation!=resident285.generation ||
       p->kind!=1 || p->slot>=128 || p->tag>=8192 || !p->mask ||
       batch_count285>=14 || batch_size285>232)return false;
    for(unsigned i=0;i<8;i++)
        if(p->alt[i]!=UINT16_MAX || p->row[2*i]!=i || p->row[2*i+1]!=i)return false;
    uint8_t b[8]={129,p->generation,p->generation>>8,p->slot,0,p->tag,p->tag>>8,p->mask};
    calls285++;trace259(1,p->kind);
    order247_insert(batch285,batch_size285,b,sizeof b);
    batch_size285+=sizeof b;batch_count285++;
    return true;
}

unsigned prefix1168(const uint64_t *records,unsigned count,unsigned y){
    if(!resident285.open || !valid || resident285.obj_slots>=128)return 0;
    nes_resident211_write_fn prior=resident285.write;
    resident285.write=emit_obj1168;
    unsigned ok=objects1167(records,count,y);
    if(!resident285.fault)resident285.write=prior;
    return ok && !resident285.fault;
}

/* The prefix has already gone through the usual rank-ordered allocation.
 * Lower-ranked fragments arriving later may not change the allocation.
 * Require an existing resident hit or a duplicate and no new plan. */
unsigned tail1168(const uint64_t *records,unsigned count,unsigned y){
    accepted_objects=0;
    if(!resident285.open || !valid || !objects_ready ||
       count<=objects_ready || count>128 || y>=224 || resident285.obj_slots>=128)return 0;
    unsigned calls=calls285;
    q.kind=1;
    for(unsigned i=objects_ready;i<count;i++){
        uint64_t v=records[i];
        if(v>>49 || ((v>>13)&511)+7>y)return 0;
        q.tag=v&8191;q.mask=(v>>38)&255;
        if(!q.mask)return 0;
        unsigned slot=nes_resident211_slot(&resident285,&video285,
                                           q.tag|((unsigned)q.mask<<13),&q);
        if(slot>=128 || calls!=calls285)return 0;
#ifdef REMEMBER1172
        REMEMBER1172(i,slot);
#endif
    }
    accepted_objects=resident285.serial;
    return 1;
}

unsigned finish1168(unsigned split){
    if(!resident285.open || !valid || !objects_ready || groups!=24 ||
       pairs!=VALUES || values!=VALUES || runs!=RUNS ||
       suffix_ready!=resident285.serial ||
       (split && accepted_objects!=resident285.serial))return 0;
    return close_batch1167();
}

unsigned abort1167(void){
    cancel1166();nes_resident211_abort(&resident285);
    return !valid && !resident285.open;
}
