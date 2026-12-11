/* SPDX-License-Identifier: MIT
 * Diagnostic foreground SPI1 owner. Same pins, 8-bit SPI and stream 0 as
 * the game path. Keep the 1173 IRQ/slots private until the last row is
 * preserved. No changes to menu, storage or production interrupt vectors. */
#include <stdint.h>
volatile uint8_t available1174; /* exclusive high-water mark from capture */
#define READY1174(id) ((id)<available1174)
#include "nes_dma1173.c"
#include <string.h>
extern unsigned cancel1170(unsigned);
extern uint8_t patch1172[],output285[];
extern uint16_t wire1166[],check1166[];

#ifdef NES_STREAM1175
const unsigned stream1175=1;
static _Alignas(4) uint8_t block[72];
#else
static _Alignas(4) uint8_t block[180];
#endif
uint8_t fine1174;
static uint8_t ordinal, blocked, serial_phase;
static uint16_t capture_id;
static uint32_t saved[6];

static unsigned idle(void) {
    return !lease && !ENABLED && !BUSY && !(SPI1->CR2 & BOTH);
}

unsigned abort1174(void) {
    blocked=1;
    unsigned drained=stop1173();
    if (drained && ordinal==21) {
        RX->M0AR=saved[0];TX->M0AR=saved[1];
        RX->PAR=saved[2];TX->PAR=saved[3];
        RX->NDTR=saved[4];TX->NDTR=saved[5];
    }
    if (drained && idle()) GPIOA->BSRR=1u<<4;
    return cancel1170(1) && drained && idle();
}

unsigned start1174(unsigned generation) {
    if (!idle() || !generation || generation>65535) return 0;
    capture_id=generation;
    ordinal=blocked=serial_phase=0;
    return 1;
}

/* A foreground move uses the TX holding register plus the shift register.
 * Read the reply even for output. A stalled peripheral must not spin
 * forever. RX19 is the aligned prefix and uses RX DMA with CPU dummy TX. */
static __attribute__((noinline)) void push(uint8_t v) {
    SPI1->DR=v;
}

#ifdef NES_STREAM1175
static unsigned chain(const uint8_t *data,uint8_t *dest,unsigned len,unsigned prefix,
                      const uint8_t *first,unsigned bytes,const uint8_t *second) {
    unsigned cut=first?4:len;
#else
static unsigned move(const uint8_t *data,uint8_t *dest,unsigned len,unsigned prefix) {
#endif
    if (blocked || !idle()) return 0;
    unsigned left=128,rd=0,wr=0;
    (void)SPI1->DR;(void)SPI1->SR;
    if (prefix) {
        DMA2->LIFCR=CLEAR;
        RX->PAR=(uint32_t)&SPI1->DR;
        RX->M0AR=(uint32_t)dest;
        RX->NDTR=len;
        RX->CR=(3u<<DMA_SxCR_CHSEL_Pos)|DMA_SxCR_MINC;
        __DMB();
        RX->CR |= DMA_SxCR_EN;
        SPI1->CR2 |= SPI_CR2_RXDMAEN;
    }
    GPIOA->BSRR=1u<<20;
    while (rd<len && left) {
        uint32_t s=SPI1->SR;
        if (s&(SPI_SR_OVR|SPI_SR_MODF)) break;
        --left;
        if (prefix) {
            if (DMA2->LISR&ERR) break;
            rd=len-RX->NDTR;
        } else if (s&SPI_SR_RXNE) {
            uint8_t value=SPI1->DR;
            if (dest) dest[rd]=value;
            ++rd;
            left=128;
        }
        if ((s&SPI_SR_TXE) && wr<len) {
#ifdef NES_STREAM1175
            if (wr==cut) {
                data=first;
                first=second;
                cut+=bytes;
                bytes=len; /* no more cuts after the last span */
            }
            push(*data++);
            ++wr;
#else
            push(data[wr++]);
#endif
            left=128;
        }
    }
    unsigned limit=512;
    while (BUSY && --limit) {}
    if (prefix) {
        SPI1->CR2 &= ~SPI_CR2_RXDMAEN;
        RX->CR &= ~DMA_SxCR_EN;
        while (ENABLED && limit) --limit;
        if (!(DMA2->LISR&DMA_LISR_TCIF0) || (DMA2->LISR&ERR)) limit=0;
        DMA2->LIFCR=CLEAR;
    }
    GPIOA->BSRR=1u<<4;
    __DMB();
    if (!limit || rd!=len || wr!=len || (SPI1->SR&(SPI_SR_OVR|SPI_SR_MODF))) {
        abort1174();
        return 0;
    }
    return 1;
}

#ifdef NES_STREAM1175
static unsigned move(const uint8_t *data,uint8_t *dest,unsigned len,unsigned prefix) {
    return chain(data,dest,len,prefix,0,0,0);
}
#endif

unsigned front1174(unsigned id,unsigned ready,uint8_t *dest) {
    static uint8_t command[180];
    if (id!=ordinal || id>=20 || !ready || !READY1174(id)) return 0;
    unsigned prefix=id==19;
    command[0]=id;command[1]=capture_id>>8;command[2]=capture_id;
#ifdef NES_STREAM1175
    /* RX19 caller reserves a 4-byte header immediately before its aligned
     * 176-byte record area. Other packets continue using the row scratch. */
    if (prefix && (!dest || ((uint32_t)dest&7)!=4)) return 0;
    uint8_t *in=prefix?dest:block;
#else
    uint8_t *in=block;
#endif
    if (!move(command,in,prefix?180:70,prefix) ||
        in[0] || in[1] || in[2] || in[3]>>6!=(prefix?3u:2u)) {
        if (!blocked) abort1174();
        return 0;
    }
    if (!id) {
        fine1174=0;
        for (unsigned j=0;j<3;j++) {
            fine1174|=(block[5+2*j]>>7)<<j;
            block[5+2*j]&=127;
        }
    }
    ++ordinal;
#ifdef NES_STREAM1175
    if (prefix) return (uint32_t)(in+4);
#else
    if (prefix) { memcpy(dest,block+4,176);return (uint32_t)dest; }
#endif
    return (uint32_t)(block+4);
}

unsigned acquire1174(void) {
    if (ordinal!=20 || blocked || !idle() || !READY1174(20)) return 0;
    saved[0]=RX->M0AR;saved[1]=TX->M0AR;
    saved[2]=RX->PAR;saved[3]=TX->PAR;
    saved[4]=RX->NDTR;saved[5]=TX->NDTR;
    if (!begin1173(capture_id)) return 0;
    ++ordinal;
    return 1;
}

unsigned detach1174(void) {
    if (ordinal!=21 || blocked || !lease || active || done!=26) return 0;
    const uint8_t *p=(const uint8_t *)take1173(25,0);
    if (!p) return 0;
#ifdef NES_STREAM1175
    /* The old DMA slot can be reused once ownership returns to SPI. */
    for (unsigned i=0;i<64;i+=4) __builtin_memcpy(block+4+i,p+i,4);
    __builtin_memcpy(block+68,p+64,2);
#else
    memcpy(block,p-4,70);
#endif
    if (!release1173(25) || !stop1173() || !idle()) return 0;
    RX->M0AR=saved[0];TX->M0AR=saved[1];
    RX->PAR=saved[2];TX->PAR=saved[3];
    RX->NDTR=saved[4];TX->NDTR=saved[5];
    ordinal=26;
    return (uint32_t)(block+4);
}

/* The output RTL consumes decoded payloads. The 4-byte envelope is a
 * diagnostic command, capture ID and operation, not a shipping opcode. */
#ifdef NES_STREAM1175
#include "nes_stream1175.h"
#else
unsigned send1174(unsigned op,unsigned generation,unsigned seq,unsigned size) {
    uint8_t packet[296];
    if (blocked || ordinal!=26 || op!=serial_phase || op>4 || !idle()) return 0;
    packet[0]=op==3?0xe9:0xe1;
    packet[1]=capture_id>>8;packet[2]=capture_id;packet[3]=op;
    if (op<2) {
        uint16_t hdr[8]={op?0x502:0x409,seq,patch1172[112]+2,0,generation,0,op?21:116,0};
        if (size!=16u+hdr[6]) return 0;
        memcpy(packet+4,hdr,16);
        memcpy(packet+20,patch1172+(op?116:0),hdr[6]);
    } else if (op==2) {
        unsigned split=8+4*(wire1166[3]&0x7fff);
        if (split>160 || size<split || size-split>132 || size!=split+8+2*((check1166[3]&0x7fff)+(wire1166[3]&0x7fff))) return 0;
        memcpy(packet+4,wire1166,split);
        memcpy(packet+4+split,check1166,size-split);
    } else if (op==3) {
        if (!size || size>292) return 0;
        memcpy(packet+4,output285,size);
    } else if (size) return 0;
    if (!move(packet,0,size+4,0)) return 0;
    ++serial_phase;
    return 1;
}

#endif
unsigned control1174(const uint8_t *txbuf,uint8_t *reply,unsigned len) {
    return serial_phase==5 && (len==7 || len==20) && move(txbuf,reply,len,0);
}
