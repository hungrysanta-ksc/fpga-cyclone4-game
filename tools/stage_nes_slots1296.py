# SPDX-License-Identifier: MIT
"""Let already accepted map DMA run before issuing a second burst."""
import sys
import stage_nes_slots1295 as prev
from stage_nes_slots1295 import once,SUB
ROOT=prev.ROOT.with_name('nes-window1296')
# One policy for both links. Keep 1295 itself available as the baseline.


def make(name,mode):
    prev.make("z18",mode,destination=ROOT/name)
    dest=ROOT/name
    src=dest/SUB/mode/'link/src'
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),'static struct right869 maps869;', '''static struct right869 maps869;
extern uint32_t ack1296;''')
    # Unsigned DWT age at 84 MHz, including wrap. Between 11.43 and
    # 14.76 ms let an already queued right prefix reach the idle consumer.
    # The 48 checked drain attempts are advisory, never an implicit receipt.
    s=once(s,'  bool adjacent=pair && count==3;', '''  if(s->hold1287 && first<32 && ack1296 &&
     (uint32_t)(nes_cost471_now()-ack1296-960000u)<280000u &&
     !wait_map880(s->plan->window,48))return fail(s,5);
  bool adjacent=pair && count==3;''')
    # Once ROM has accepted the first tile plan the queue is still free
    # until a tile descriptor is claimed. Complete the adjacent prefix.
    s=once(s,'if(!*active || s->plan->sent || rows>18 || s->plan->bulk_pending)',
             'if(!*active || rows>18 || s->plan->bulk_pending || s->plan->bulk_valid)')
    f.write_text(s)
    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),'#include "nes_cost471.h"', '''#include "nes_cost471.h"
uint32_t ack1296;''')
    # Timestamp the quiet pre-poll, not the final ACK. Borrowing SPI for
    # input can make that ACK several ms late. Reason 3 (new SEAL) has
    # already become reason 2 and overwrites this hint even after a restart.
    s=once(s,' if(reason==2 && !progress && r->state==NES_NATIVE165_IDLE',''' if(reason==2)
  ack1296=!progress && r->state==NES_NATIVE165_COMPLETE ? nes_cost471_now() : 0;
 if(reason==2 && !progress && r->state==NES_NATIVE165_IDLE''')
    f.write_text(s)
    # A repeated map run can overlap its own output (especially distance 1).
    # Two advancing pointers retain that ordering, without two indices.
    f=src/'nes_native165.c'
    f.write_text(once(f.read_text(),'   while(len--){dst[at]=dst[at-back];at++;}', '''   uint16_t *out=dst+at;
   const uint16_t *in=out-back;
   at+=len;
   do {*out++=*in++;} while(--len);'''))


if __name__=='__main__':
    make(*sys.argv[1:])
