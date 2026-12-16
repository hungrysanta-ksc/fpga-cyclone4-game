# SPDX-License-Identifier: MIT
"""M4B only. A borrows a block, B changes the SPI divider, C combines them."""
import sys
from stage_nes_hybrid1275 import BASE, Path, once, stage

ROOT=BASE/'probes/nes-window1277'

def make(folder,mode,variant):
    stage(folder,mode)
    src=folder/mode/'link/src'
    if variant in ('B','C','D','E','F'):
        f=src/'nes_native165_bulk.inc'
        f.write_text(once(f.read_text(), 'SPI1->CR1=SPI_CR1_MSTR|SPI_CR1_SSM|SPI_CR1_SSI|(4u<<SPI_CR1_BR_Pos);',
            """/* Only the M4B host PLL endpoints sample at 84 MHz.
  * Leave observer, diagnostic, menu and all other boards at /32. */
 extern uint8_t nes_board_id;
 unsigned op=tx[0];
 bool host=nes_board_id==0x95 && ((op-0xd0u)<4u || (op-0xe0u)<2u || (op-0xe8u)<3u);
 SPI1->CR1=SPI_CR1_MSTR|SPI_CR1_SSM|SPI_CR1_SSI|((host?3u:4u)<<SPI_CR1_BR_Pos);"""))
    if variant in ('A','C','D','E','F'):
        f=src/'nes_plan_service200.c'
        f.write_text(once(f.read_text(),"""  if(!wait485(p))return false;
 }
 return fail(p,6);
}

bool nes_plan200_retire""","""  /* A fully checked E8 with no descriptor and no END can lend one
   * transfer opportunity. Only after the planner has returned. The
   * input receiver will not issue D3 until final ACK and EA. */
  if(!flags && i>=2 && (i&3)==2 && p->window && p->window->wait){
   if(!p->window->wait(p->window->ctx,p->window->guard,6,false))return fail(p,2);
  }else if(!wait485(p))return false;
 }
 return fail(p,6);
}

bool nes_plan200_retire"""))
        f=src/'nes_native_runtime165.c'
        f.write_text(once(f.read_text(),' bool input_wait=reason<=1',""" if(reason==6){
  if(nes_board_id==0x95 && s->resident && s->resident->open && s->resident->prepared &&
     s->plan.ending && !s->plan.finished && s->plan.bank_history==2 &&
     r->state!=NES_NATIVE165_COMPLETE) reason=4;
  else reason=0;
 }
 bool input_wait=reason<=1"""))
    if variant in ('E','F'):
        f=src/'nes_native_sink165.c'
        s=f.read_text()
        if variant=='E':
            s=once(s,'if(!wait_map880(w,reads))return fail(s,5);',"""if(!wait_map880(w,reads))return fail(s,5);
   /* The first receipt may describe only the shorter left run. Leave
    * the consumer empty for a second selection while borrowing D1. */
   extern uint8_t nes_board_id;
   if(nes_board_id==0x95 && (w->status_flags&8) && w->wait &&
      !w->wait(w->ctx,w->guard,4,false))return fail(s,5);""")
        else:
            s=once(s,'if(!wait_map880(w,reads))return fail(s,5);',"""extern uint8_t nes_board_id;
   if(!wait_map880(w,nes_board_id==0x95 ? 1 : reads))return fail(s,5);""")
        f.write_text(s)
    if variant=='D':
        f=src/'nes_native_sink165.c'
        f.write_text(once(f.read_text(),' if(reuse && !send635(s,p,r->target))return false;',""" /* A large map can pre-upload during an empty queue. Let the
  * consumer report one actual idle map DMA, never substitute the
  * progress hint for a verified receipt or the SEAL barrier. */
 extern uint8_t nes_board_id;
 if(reuse && nes_board_id==0x95 && s->plan && s->plan->window &&
    __builtin_popcountll(r->map_upload)>=16 && !s->strip_dma_seen &&
    !wait_map880(s->plan->window,16))return fail(s,5);
 if(reuse && !send635(s,p,r->target))return false;"""))
    for f in list(src.glob('nes_*.c'))+[src/'nes_runtime_board165.inc']:
        s=f.read_bytes()
        for prefix in [b'debug',b'DEBUG',b'edition=',b'buf[1]=']:
            s=s.replace(prefix+b'1275',prefix+b'1277')
        f.write_bytes(s)

if __name__=='__main__':
    variant=sys.argv[1]
    assert variant in ('A','B','C','D','E','F')
    for mode in sys.argv[3:]:make(ROOT/sys.argv[2],mode,variant)
