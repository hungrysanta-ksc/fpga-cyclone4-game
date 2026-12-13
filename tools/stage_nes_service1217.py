# SPDX-License-Identifier: MIT
"""Idle only in foreground. Let the existing output loop keep its credit/ACK work."""
from pathlib import Path
import sys
from stage_nes_paced1216 import run,stage as paced,once

SERVICE = """
#include "config.h"
#include "bits.h"
extern volatile int wokefromtimer;
/* No borrowed timer across an SPI call, menu callback, or other service.
 * An unrelated wake returns to guard. PRIMASK closes the test/WFI race.
 * TIM2 is the same 84 MHz countdown and ISR used by sleep_ms. */
__attribute__((noinline)) bool first1217(struct nes_native165 *r,bool foreground){
 if(r->state!=NES_NATIVE165_IDLE || r->ready183 || !r->status183[0])return true;
 uint32_t then;
 memcpy(&then,r->status183+4,4);
 uint32_t age=nes_cost471_now()-then;
 if(age<11200 && --r->status183[0]){
  if(!foreground)return false; /* continue the output caller, no nested SPI */
  if(__get_PRIMASK() || __get_IPSR() || __get_BASEPRI() ||
     (TIM2->CR1 & TIM_CR1_CEN) || !(TIM2->DIER & TIM_DIER_UIE) ||
     (NVIC->ISER[0] & (1u<<TIM2_IRQn)))return false;
  __disable_irq();
  BITBAND(TIM2->SR,TIM_SR_UIF_Pos)=0;
  NVIC_ClearPendingIRQ(TIM2_IRQn);
  wokefromtimer=0;
  TIM2->CNT=11200-age;
  NVIC_EnableIRQ(TIM2_IRQn);
  TIM2->CR1=TIM_CR1_URS|TIM_CR1_DIR|TIM_CR1_OPM|TIM_CR1_CEN;
  __DSB();__WFI();
  __enable_irq();__ISB();
  NVIC_DisableIRQ(TIM2_IRQn);
  TIM2->CR1=0;
  BITBAND(TIM2->SR,TIM_SR_UIF_Pos)=0;
  NVIC_ClearPendingIRQ(TIM2_IRQn);
  if(!wokefromtimer)return false;
 }
 r->status183[0]=0;
 return true;
}
"""


def stage(src,out):
    paced(src,out)
    rt=out.with_name("nes_native_runtime165.c")
    code=rt.read_text()
    code=once(code,"static bool wait634(",SERVICE+"\nstatic bool wait634(")
    code=once(code,"if(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE){",
              "if(s->prefetch_left && r->state!=NES_NATIVE165_COMPLETE && first1217(r,false)){")
    code=once(code,"}else if(r->state!=NES_NATIVE165_COMMITTED){",
              "}else if(r->state!=NES_NATIVE165_COMMITTED && first1217(r,true)){")
    rt.write_text(code)


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
