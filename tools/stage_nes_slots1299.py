# SPDX-License-Identifier: MIT
"""Start immutable map transfers early. Overlap SPI settling with ownership checks."""
import sys
from unittest.mock import patch
import stage_nes_slots1297 as prev
from stage_nes_slots1297 import once, SUB, cut
ROOT=prev.ROOT.with_name('nes-window1299')


def make(name,mode):
    if name not in ('sense','burst') or mode not in ('release','debug'):
        raise ValueError((name,mode))
    with patch.object(prev,'ROOT',ROOT):
        prev.make(name,mode)
    src=ROOT/name/SUB/mode/'link/src'
    f=src/'nes_native165_bulk.inc'
    s=once(f.read_text(),'void wait1279(', 'bool settle1299(')
    s=once(s,'io->wait_us(io->ctx,2);return;','io->wait_us(io->ctx,2);return nes_cf86_check094();')
    s=once(s,' if(nes_return_failed())return;\n struct nes_diag_wait',' struct nes_diag_wait')
    s=once(s,''' while(!BITBAND(TIM2->SR,TIM_SR_UIF_Pos)){
  if(!nes_diag_wait_step(&wait)){nes_return_fail(NES_DIAG_TIMER);break;}
 }''',''' bool owned;
 do {
  owned=nes_cf86_check094();
  if(BITBAND(TIM2->SR,TIM_SR_UIF_Pos))break;
  if(!nes_diag_wait_step(&wait)){nes_return_fail(NES_DIAG_TIMER);owned=false;break;}
 } while(owned);''')
    s=once(s,'TIM2->CR1=0;', 'TIM2->CR1=0;return owned;')
    old='wait1279(io,host);\n if(!nes_cf86_check094())goto fail;'
    assert s.count(old)==3
    s=s.replace(old,'if(!settle1299(io,host))goto fail;')
    s=once(s,'wait1279(io,host);','if(!settle1299(io,host))goto fail;')
    f.write_text(s)
    f=src/'nes_dma182.inc'
    f.write_text(once(f.read_text(),' if(!nes_cf86_check094())return false;\n __DMB();',' /* Checked by settle1299 immediately before this call. */\n __DMB();'))
    f=src/'nes_native_sink165.c'
    z=cut(f.read_text(),'  if(s->hold1287 && first<32 && ack1296','  bool adjacent=', '''  /* Held-service map copies can check the beam while still owning
   * the token. Do not stall the left page on the progress bit. */
''')
    # Three or more affected columns cost a full two-bank compare if
    # encoded as a strip. Keep the prior high-sprite-pressure condition.
    z=cut(z,'((cols>>__builtin_ctz(cols))>7',' &&\n    !s->plan->sent && !s->map_next','((cols>>__builtin_ctz(cols))>3 || ((stale&7) && (stale>>8) && overlap1287(s->plan->ctx)))')
    f.write_text(z)
    f=src/'nes_native_runtime165.c'
    # At the start of row g, [0,g) has immutable slot assignments.
    # Limit the left mask to these rows, and retain all four-head credit
    # and bulk priority checks. The cursor records what actually went out.
    s0=once(f.read_text(),'return prefix1295(&s->sink,s->video,rows,s->resident->map_stale[s->resident->target]>>32,active);','''uint64_t stale=s->resident->map_stale[s->resident->target];
 if(!prefix1295(&s->sink,s->video,rows,stale>>32,active))return false;
 if(*active && rows<32 && rows>=9 && s->plan.sent && s->sink.hold1287<12){
  bool ready;
  if(!nes_plan527_map_credit(&s->plan,&ready))return false;
  if(ready)return map527(&s->sink,s->video,(stale|s->video->map_dirty)&((1u<<rows)-1),1);
 }
 return true;''')
    f.write_text(s0)

    # Ownership is checked on the first timer poll (including sticky
    # failure) and every subsequent iteration before returning.
    s=once(s,'if(!nes182_run())','if(!nes182_run(host))')
    s=once(s,'if(host ? !idle1279() : (','if(!host && (')
    f=src/'nes_native165_bulk.inc'
    f.write_text(s)
    f=src/'nes_dma182.inc'
    s=once(f.read_text(),'nes182_run(void)','nes182_run(bool host)')
    # One checked poll reads both DMA completion and peripheral idle.
    s=once(s,'if((flags&NES182_ERRORS)||(NES165_SR()&NES165_ERRORS))','uint32_t sr=NES165_SR();\n  if((flags&NES182_ERRORS)||(sr&NES165_ERRORS))')
    s=once(s,'&& !left){__DMB();return true;}', '''&& !left){
   __DMB();
   return !host || (sr&(SPI_SR_TXE|SPI_SR_BSY))==SPI_SR_TXE || idle1279();
  }''')
    f.write_text(s)
    f=src/'nes_cf86_session094.c'
    s=f.read_text().replace('get_snes_reset()', '(!BITBAND(SNES_RESET_REG->GPIO_I,SNES_RESET_BIT))')
    if name=='sense' and mode=='release':
        s=cut(s,' if(phase094==DISPLAY146 && nes_allow_cart_reset1057',' return reset_ok&&',''' bool reset_ok;
 if(phase094==DISPLAY146 && !nes_cart_reset1057){
  reset_ok=!asserted;
  if(asserted && nes_allow_cart_reset1057){
   snes_reset(1);nes_cart_reset1057=true;reset_ok=true;
  }
 }else reset_ok=phase094==RELEASING146 || asserted;
''')
    s=s.replace('!fpga_get_done()','!BITBAND(FPGA_DONEREG->GPIO_I, FPGA_DONEBIT)')
    f.write_text(s)
    f=src/'nes_native165_bulk.inc'
    s=once(f.read_text(),'nes_diag_wait_start(3,100168)','{nes_diag_ticks(),3,100168}')
    f.write_text(s)

if __name__=='__main__':
    make(*sys.argv[1:])
