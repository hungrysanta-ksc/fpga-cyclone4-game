/* SPDX-License-Identifier: MIT
 * M4 pilot. Retain only acknowledged target pages, never the previous frame
 * by default. Objects below are allocated in the diagnostic ELF.
 */
#include "nes_delta231.h"
#include <string.h>

extern struct nes_native_video165 video285;
extern struct nes_resident211 resident285;
enum { WORDS = 768, VALUES = 38, RUNS = 24 };
static uint16_t history[2][WORDS], gen[2], epoch[2];
static unsigned valid;
uint16_t wire1166[4+VALUES*2], check1166[4+RUNS+VALUES];

static const uint8_t *page(void) { return video285.map+2048; }
static unsigned target(void) { return resident285.target ^ 1u; } /* SNES test bank numbering */
static unsigned generation(void) { return resident285.generation+904u; }
void cancel1166(void) { valid=0; }

unsigned acknowledge1166(unsigned session) {
    unsigned b=target();
    if (!session || !resident285.displayed || resident285.active!=resident285.target ||
        resident285.open || resident285.fault) return 0;
    memcpy(history[b],page(),sizeof history[b]);
    gen[b]=generation();
    epoch[b]=session;
    valid|=1u<<b;
    return 1;
}

static int eligible(unsigned session,unsigned previous) {
    unsigned b=target();
    return resident285.open && resident285.prepared && !resident285.fault &&
        resident285.target!=resident285.active && (valid&(1u<<b)) &&
        epoch[b]==session && gen[b]==previous && previous+2u==generation();
}

/* Produce sorted address/data pairs. No run detection or tag sharing. */
unsigned records1166(unsigned session,unsigned previous) {
    if (!eligible(session,previous)) return 0;
    const uint16_t *old=history[target()];
    const uint8_t *src=page();
    unsigned n=0;
    wire1166[0]=session;
    wire1166[1]=previous;
    wire1166[2]=generation();
    wire1166[3]=(target()<<15)|VALUES;
    for (unsigned i=0;i<WORDS;i++) {
        unsigned w=src[i*2]|((unsigned)src[i*2+1]<<8);
        if (w==old[i]) continue;
        if (n==VALUES) return 0;
        wire1166[4+n*2]=i;
        wire1166[5+n*2]=w;
        ++n;
    }
    return n==VALUES;
}

/* Reverse byte comparison of the original pages. No input from wire1166,
 * the FPGA span detector or its counters. Reject unsupported shapes. */
unsigned reference1166(unsigned session,unsigned previous) {
    if (!eligible(session,previous)) return 0;
    unsigned b=target(), cursor=WORDS, tags=4+RUNS, data=4+RUNS+VALUES;
    const unsigned char *old=(const unsigned char *)history[b], *src=page();
    unsigned length=0;
    while (cursor) {
        --cursor;
        unsigned off=cursor*2;
        if (src[off]!=old[off] || src[off+1]!=old[off+1]) {
            if (++length>3 || data==4+RUNS) return 0;
            check1166[--data]=(unsigned)src[off+1]*256+src[off];
            if (cursor) continue;
        }
        if (length) {
            if (tags==4) return 0;
            unsigned start=cursor+(src[off]==old[off] && src[off+1]==old[off+1]);
            check1166[--tags]=length*1024+start;
            length=0;
        }
    }
    check1166[0]=session;
    check1166[1]=gen[b];
    check1166[2]=generation();
    check1166[3]=32768*b+RUNS;
    return tags==4 && data==4+RUNS;
}
