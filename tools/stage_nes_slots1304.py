# SPDX-License-Identifier: MIT
"""Two NROM links. Only the gameplay SPI fast path differs apart from the log edition."""
from unittest.mock import patch
import sys
import stage_nes_slots1303 as base
from stage_nes_hybrid1275 import once

def root(edition):
    assert edition in (1304,1305)
    return base.ROOT.with_name(f'nes-window{edition}')

def link(edition,trial='paired'):
    return root(edition)/trial/base.LINK.relative_to(base.FINAL)

def stage(edition,mode,trial='paired'):
    target=link(edition,trial)
    with patch.object(base,'LINK',target),patch.object(base,'FINAL',root(edition)/trial):
        base.stage(mode)
    src=target/mode/'link/src'
    if mode=='debug':
        count=0
        for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
            old=data=f.read_bytes()
            for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                count+=data.count(prefix+b'1303')
                data=data.replace(prefix+b'1303',prefix+str(edition).encode())
            if old!=data:f.write_bytes(data)
        assert count==7
    f=src/'nes_resident211.c'
    f.write_text(once(f.read_text(),
        'if(slot==stop)for(unsigned i=first;i<stop;i++)if(!bit(s->used,base+i)){slot=i;break;}',
        '''/* Move by two slots per presentation. Rotate only the full NROM OBJ replacement scan. Never evict
   * a tile already referenced in this frame. Tag, mask and target
   * resident bits still decide whether the actual write can be skipped. */
  if(slot==stop)for(unsigned i=first;i<stop;i++){
   unsigned j=kind && nes_board_id==0xa7 ? (2*s->serial+i)&127 : i;
   if(!bit(s->used,base+j)){slot=j;break;}
  }'''))
    f=src/'nes_native_runtime165.c'
    f.write_text(once(f.read_text(),'if(nes_board_id==0x95 && s->resident &&',
        '''/* Only lend a checked empty E8 interval. Use the existing one-block
     * budget, CRC and STOP checks, without borrowing D3 or a display ACK. */
  if((nes_board_id==0x95 || nes_board_id==0xa7) && s->resident &&'''))
    # Keep the debug image within Flash using link-time size optimization.
    mk=src/'Makefile'
    mk.write_text(mk.read_text()+'\n$(OBJDIR)/nes_rom_spi.o $(OBJDIR)/nes_budget210.o $(OBJDIR)/nes_cost471.o : CFLAGS += -flto -Oz\n')
    if edition==1305:
        f=src/'nes_native165_bulk.inc'
        s=once(f.read_text(),'Only the M4B host PLL endpoints','The M4B and NROM host PLL endpoints')
        f.write_text(once(s,'bool host=nes_board_id==0x95 &&','bool host=(nes_board_id==0x95 || nes_board_id==0xa7) &&'))

if __name__=='__main__': stage(int(sys.argv[1]),*sys.argv[2:])
