# SPDX-License-Identifier: MIT
"""Keep the 1278 receiver and specialize M4B's four fixed 2us TIM2 waits."""
import sys
from stage_nes_joint1278 import stage, once, ROOT as PREV

ROOT=PREV.with_name('nes-window1279')
FIXED="""
/* nes_return_delay(2,false) specialized to TIM2 at 84 MHz. Identical
 * countdown, tick deadline, poll cap and sticky failure handling. */
static __attribute__((noinline)) void wait1279(const struct nes_rom_spi_io *io,bool host){
 if(!host || io->wait_us!=wait_us){io->wait_us(io->ctx,2);return;}
 if(nes_return_failed())return;
 struct nes_diag_wait wait=nes_diag_wait_start(3,100168);
 BITBAND(TIM2->SR,TIM_SR_UIF_Pos)=0;
 TIM2->CNT=168;
 TIM2->CR1=TIM_CR1_URS|TIM_CR1_DIR|TIM_CR1_CEN;
 while(!BITBAND(TIM2->SR,TIM_SR_UIF_Pos)){
  if(!nes_diag_wait_step(&wait)){nes_return_fail(NES_DIAG_TIMER);break;}
 }
 BITBAND(TIM2->SR,TIM_SR_UIF_Pos)=0;
 TIM2->CR1=0;
}
"""
def make(trial,mode):
    assert trial in ('B02','B03')
    folder=ROOT/trial
    stage(folder,mode)
    src=folder/mode/'link/src'
    path=src/'nes_native165_bulk.inc'
    s=path.read_text()
    assert s.count('io->wait_us(io->ctx,2);')==4
    s=s.replace('io->wait_us(io->ctx,2);','wait1279(io,host);')
    s=once(s,'#include "nes_dma182.inc"',FIXED+'\n#include "nes_dma182.inc"')
    if trial=='B03':
        # A single session-checked sample can certify both flags. Never
        # use the SR read preceding TC/NDTR. Slow case polls with both
        # predicates and still checks session and SPI errors on every read.
        s=once(s,'#include "nes_dma182.inc"',"""static bool idle1279(void){
 for(unsigned i=0;i<512;++i){
  if(!nes_cf86_check094())return false;
  uint32_t sr=NES165_SR();
  if(sr&NES165_ERRORS)return false;
  if((sr&(SPI_SR_TXE|SPI_SR_BSY))==SPI_SR_TXE)return true;
 }
 return false;
}
#include "nes_dma182.inc" """.rstrip())
        s=once(s,'if(!nes165_wait(SPI_SR_TXE,true)||!nes165_wait(SPI_SR_BSY,false))goto fail;',
               'if(host ? !idle1279() : (!nes165_wait(SPI_SR_TXE,true)||!nes165_wait(SPI_SR_BSY,false)))goto fail;')
    path.write_text(s)
    for f in list(src.glob('nes_*.c'))+[src/'nes_runtime_board165.inc']:
        buf=f.read_bytes()
        for prefix in [b'debug',b'DEBUG',b'edition=',b'buf[1]=']:
            buf=buf.replace(prefix+b'1278',prefix+b'1279')
        f.write_bytes(buf)

if __name__=='__main__':
    for mode in sys.argv[2:]:make(sys.argv[1],mode)
