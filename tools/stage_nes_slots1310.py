# SPDX-License-Identifier: MIT
"""NROM cold map suffix and bounded input tail after the usual E0."""
import sys
from unittest.mock import patch
import stage_nes_slots1309 as prev
from stage_nes_hybrid1275 import once

ROOT=prev.ROOT.with_name('nes-window1310')
def link(trial):
    return ROOT/trial/prev.link(trial).relative_to(prev.ROOT/trial)

def stage(mode,trial):
    path=link(trial)
    with patch.object(prev,'ROOT',ROOT):
        prev.stage(mode,trial)
    src=path/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            old=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1309')
                data=data.replace(prefix+b'1309',prefix+b'1310')
            if old!=data:f.write_bytes(data)
        assert count==7
    f=src/'nes_native_sink165.c'
    s=once(f.read_text(),'  if(g==32 && nes_board_id==0x95', '''  /* Only fold the immutable, completely dirty suffix on cold NROM.
   * Use the existing long word fill, never inherit an unconfirmed row.
   * The final packet retains tile service, receipt and WRAM coverage. */
  if(!early && nes_board_id==0xa7 && mask==UINT64_MAX && g>=32 && g<=60){
   const uint8_t *tail=p->map+64*g;
   unsigned length=(64-g)*64;
   if(!memcmp(tail,tail+2,length-2))
    return packet_wire(s,5,2,64*g,tail,2,length);
  }
  if(g==32 && nes_board_id==0x95''')
    f.write_text(s)
    f=src/'nes_native_runtime165.c'
    s=once(f.read_text(),'if(reason==3){s->prefetch_left=17;reason=2;}',
        'if(reason==3){s->prefetch_left=nes_board_id==0xa7?21:17;reason=2;}')
    s=once(s,'s->frames<2 && (s->prefetch_left&3)==1',
        '(s->prefetch_left<=4 || (s->frames<2 && (s->prefetch_left&3)==1))')
    s=once(s,'   /* Recheck the first two display receipts between at most four',
        '''   /* At the original 17-block cutoff, return to E0 first. Only a
    * still-pending receipt can lend another block, one per E0, up to four.
    * Recheck the first two display receipts between at most four''')
    if mode=='debug':
        # Separate budget tail, 168 records followed by 12 x 8 words.
        s=s.replace('1832','1760').replace('1892','1856').replace('12*5+1','12*8+5')
        s=s.replace('3008+180*24','3008+168*24').replace('if(k<180)','if(k<168)')
        s=once(s,'memset(ptrcache+1760,0,12*20);','memset(ptrcache+1760,0,4*(12*8+5));')
        s=once(s,'ptrcache+1760+5*','ptrcache+1760+8*')
        s=once(s,' bool ok=s->transfer(s->ctx,tx,rx,n);',''' /* Observations only. A prefetch can precede the previous ACK.
  * Keep its signed displacement rather than charging it twice. */
 if(nes_board_id==0xa7 && opcode==0xd1 && s->receiver->state==NES_NATIVE165_IDLE)
  ptrcache[1857]=nes_cost471_now();
 bool ok=s->transfer(s->ctx,tx,rx,n);
 if(nes_board_id==0xa7){
  if(opcode==0xd2 && s->receiver->state==NES_NATIVE165_COMPLETE)
   ptrcache[1858]=nes_cost471_now();
 }''')
        # E1 uses the same TX/RX buffer. Reason 3 is reached only after
        # the complete SEAL transaction, before the first borrowed block.
        s=once(s,'if(reason==3){s->prefetch_left=', 'if(reason==3){if(nes_board_id==0xa7)ptrcache[1859]=nes_cost471_now();s->prefetch_left=')
        # Capture current input before the output stage borrows the receiver.
        s=once(s,'  finish_header950();','''  uint32_t first1310=ptrcache[1857],last1310=ptrcache[1858];
  finish_header950();''')
        s=once(s,'    peak[4]=now-cost_mark471;', '''    peak[4]=now-cost_mark471;
    peak[5]=first1310-prev;
    peak[6]=last1310-prev;
    peak[7]=now-ptrcache[1859];''')
    f.write_text(s)
    mk=src/'Makefile'
    if mode=='debug':
        main=src/'main.c'
        main.write_text(once(main.read_text(),'section(".fwhdr")','used,section(".fwhdr")'))
        mk.write_text(mk.read_text()+'\n$(OBJDIR)/main.o : CFLAGS += -flto -Oz\n')

if __name__=='__main__':stage(*sys.argv[1:])
