/* SPDX-License-Identifier: MIT
 * 1173 capture tail. Exclusive SPI1 lease, SPI configured by caller.
 * The owner dispatches RX TC/error and TX error to irq1173 and calls
 * stop1173 on deadline, cancellation or return to the ordinary SPI path.
 * No attempt to resume a partial generation. */
#include "stm32f401xc.h"

#define RX DMA2_Stream0
#define TX DMA2_Stream3
#define BOTH (SPI_CR2_RXDMAEN | SPI_CR2_TXDMAEN)
#define COMPLETE (DMA_LISR_TCIF0 | DMA_LISR_TCIF3)
#define ERR (DMA_LISR_TEIF0 | DMA_LISR_TEIF3 | DMA_LISR_DMEIF0 | DMA_LISR_DMEIF3)
#define CLEAR (COMPLETE | ERR | DMA_LISR_HTIF0 | DMA_LISR_HTIF3 | DMA_LISR_FEIF0 | DMA_LISR_FEIF3)
#define COMMON ((3u<<DMA_SxCR_CHSEL_Pos) | DMA_SxCR_MINC | DMA_SxCR_TEIE | DMA_SxCR_DMEIE)
#define ENABLED ((RX->CR | TX->CR) & DMA_SxCR_EN)
#define BUSY (SPI1->SR & SPI_SR_BSY)

static uint8_t tx[70];
static _Alignas(4) uint8_t rx[2][72];
static volatile uint8_t head, done, active, lease, failed;
static uint32_t old[4];

static void clear1173(void) {
    DMA2->LIFCR=CLEAR;
    NVIC_ClearPendingIRQ(DMA2_Stream0_IRQn);
    NVIC_ClearPendingIRQ(DMA2_Stream3_IRQn);
    __DSB();
}

static unsigned halt(void) {
    active=0;
    failed=1;
    SPI1->CR2 &= ~BOTH;
    RX->CR &= ~DMA_SxCR_EN;
    TX->CR &= ~DMA_SxCR_EN;
    unsigned limit=512;
    while ((ENABLED || BUSY) && --limit) {}
    GPIOA->BSRR=1u<<4;
    if (!limit) return 0; /* lock out reuse until quiescent */
    (void)SPI1->DR;
    (void)SPI1->SR;
    clear1173();
    RX->CR=old[0]; TX->CR=old[1];
    RX->FCR=old[2]; TX->FCR=old[3];
    lease=0;
    return 1;
}

unsigned stop1173(void) {
    uint32_t mask=__get_PRIMASK();
    __disable_irq();
    unsigned ok=!lease || halt();
    __set_PRIMASK(mask);
    return ok;
}

/* Called under the lease lock. Never touch an unread destination. */
static void launch(void) {
    if (active || done==26 || done-head>=2) return;
#ifdef READY1174
    if (!READY1174(done)) return;
#endif
    unsigned n=done==24 ? 36 : 70;
    tx[0]=done;
    RX->M0AR=(uint32_t)rx[done&1];
    RX->NDTR=TX->NDTR=n;
    active=1;
    __DMB();
    GPIOA->BSRR=1u<<20;
    RX->CR |= DMA_SxCR_EN;
    TX->CR |= DMA_SxCR_EN;
    SPI1->CR2 |= BOTH;
}

unsigned begin1173(uint16_t generation) {
    uint32_t mask=__get_PRIMASK();
    __disable_irq();
    if (lease || ENABLED || BUSY || (SPI1->CR2 & BOTH)) {
        __set_PRIMASK(mask);
        return 0;
    }
    old[0]=RX->CR; old[1]=TX->CR;
    old[2]=RX->FCR; old[3]=TX->FCR;
    (void)SPI1->DR;
    (void)SPI1->SR;
    clear1173();
    RX->PAR=TX->PAR=(uint32_t)&SPI1->DR;
    RX->FCR=TX->FCR=0;
    RX->CR=COMMON | DMA_SxCR_TCIE | (3u<<DMA_SxCR_PL_Pos);
    TX->CR=COMMON | DMA_SxCR_DIR_0 | (2u<<DMA_SxCR_PL_Pos);
    TX->M0AR=(uint32_t)tx;
    tx[1]=generation>>8;
    tx[2]=generation;
    head=done=20;
    failed=0;
    lease=1;
    launch();
    __set_PRIMASK(mask);
    return 1;
}

unsigned irq1173(void) {
    uint32_t mask=__get_PRIMASK();
    __disable_irq();
    uint32_t s=DMA2->LISR;
    unsigned ok=0;
    if (lease && active && (s & (ERR | DMA_LISR_TCIF0))) {
        unsigned n=64;
        while (BUSY && --n) {}
        __DMB();
        unsigned tag=rx[done&1][3]>>6;
        if ((s & (ERR|COMPLETE))!=COMPLETE || RX->NDTR || TX->NDTR ||
            ENABLED || !n || (SPI1->SR & (SPI_SR_OVR|SPI_SR_MODF)) ||
            tag!=(done==24 ? 3u : 2u)) {
            halt();
        } else {
            SPI1->CR2 &= ~BOTH;
            GPIOA->BSRR=1u<<4;
            clear1173();
            active=0;
            ++done;
            launch();
            ok=1;
        }
    }
    __set_PRIMASK(mask);
    return ok;
}

/* Keep the slot pinned through row consumption. The OBJ suffix belongs
 * after the existing 22 records. Use aligned copies for those 32 bytes. */
unsigned take1173(unsigned id, uint8_t *dest) {
    if (failed || head!=id || done<=id) return 0;
    __DMB();
    uint8_t *src=rx[id&1];
    if (id==24) {
        for (unsigned i=0;i<32;i+=4) __builtin_memcpy(dest+i,src+4+i,4);
    } else {
        dest=src+4;
    }
    return (uint32_t)dest;
}

unsigned release1173(unsigned id) {
    uint32_t mask=__get_PRIMASK();
    __disable_irq();
    unsigned ok=!failed && head==id && id<done;
    if (ok) {
        __DMB();
        ++head;
        launch();
    }
    __set_PRIMASK(mask);
    return ok;
}
