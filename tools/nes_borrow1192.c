/* SPDX-License-Identifier: MIT */
/* Exercise a serialized SPI borrow between a submitted output fence and EA.
 * The checked old E0 receipt and tile rearm run through the linked firmware.
 * Only the already-submitted output context is seeded by the bench. */
#ifdef LINKED1192
#include "nes_native_runtime165.h"
extern bool runtime_guard(void *);
extern bool runtime_transfer(void *,const uint8_t *,uint8_t *,unsigned);
extern bool wait634(void *,bool (*)(void *),unsigned,bool);
#else
#include "runtime1192.c"
#define runtime_guard guard
#define runtime_transfer transfer
#endif
#include <string.h>
extern bool board_wire(void *,const uint8_t *,uint8_t *,unsigned);
extern uint32_t board_ticks(void *);
extern bool board_service(void *);

static struct nes_native_runtime165 *const rt=(void *)0x20018000;
static struct nes_native165 *const input=(void *)0x20020000;

void setup1192(unsigned oldgen,unsigned old_tiles,unsigned borrow) {
    struct nes_native_runtime165 *s=rt;
    memset(s,0,sizeof(*s));
    s->receiver=input;
    s->transfer=board_wire;
    s->ticks=board_ticks;
    s->service=board_service;
    s->limit=0x7fffffff;
    struct nes_sink_window184 *w=&s->transport;
    w->guard=runtime_guard;
    w->transfer=runtime_transfer;
    w->ctx=s;
    w->wait=borrow ? wait634 : 0;
    w->initialized=true;
    w->poll_limit=65536;
    w->sent=1;
    w->last[0]=3;
    w->last[4]=oldgen;
    w->last[5]=oldgen>>8;
    w->last[8]=oldgen;
    w->last[9]=oldgen>>8;
    s->sink.generation=oldgen;
    struct nes_plan200 *p=&s->plan;
    p->transfer=runtime_transfer;
    p->guard=runtime_guard;
    p->ctx=s;
    p->window=w;
    p->sink=&s->sink;
    p->poll_limit=65536;
    p->generation=oldgen;
    p->sent=old_tiles;
    p->started=p->finished=true;
}

bool receive1192(unsigned groups,unsigned final_only) {
    uint8_t receipt[12];
    if(rt->transport.wait && !wait634(rt,runtime_guard,3,false)) return false;
    if(!nes_window184_drain(&rt->transport,receipt)) return false;
    if(groups){
        uint8_t fence[16]={7};
        memcpy(fence+4,rt->transport.last+4,6);
        if(!nes_window184_enqueue(&rt->transport,fence,sizeof(fence))) return false;
        if(!nes_window184_drain(&rt->transport,receipt)) return false;
    }
    /* The drain checks generation, serial, opcode, status and sent/retired. */
    rt->sink.displayed=true;
    rt->sink.last_generation=rt->sink.generation;
    if(!nes_plan200_retire(&rt->plan)) return false;
    if(final_only) return true;
    while(input->state!=NES_NATIVE165_COMPLETE)
        if(!nes_native165_poll(input,runtime_transfer,rt)) return false;
    if(!nes_native165_prepare(input,true,runtime_transfer,rt)) return false;
    while(input->state!=NES_NATIVE165_COMMITTED)
        if(!nes_native165_poll(input,runtime_transfer,rt)) return false;
    nes_native165_consumed(input);
    return true;
}
