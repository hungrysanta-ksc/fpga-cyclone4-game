# SPDX-License-Identifier: MIT
"""Track writes between accepted snapshots on large SRAM-backed CHR boards."""
from pathlib import Path
from shutil import copytree,copyfile
from jbr1451_board import patch, JAPAN, OUT as OLD
import sys

OUT=OLD.parent.parent/'nes-window1452'
BOARDS={'jbk':OLD/'trial07/jbk'}

def count_enable(b):
    p=b/'nes_rom_loader.sv'
    text=p.read_bytes().decode('latin1')
    eol='\r\n' if '\r\n' in text else '\n'
    old=text[text.index(' wire count_stop='):text.index(' // 219: use the enabled-data')]
    new=""" // STOP and RELEASE advance use the same no-control predicate.
 // RELEASE is already in idle_stop_phase, so STOP always clears it.
 wire count_begin=!commands_blocked && load_begin && !load_end && !start &&
     !stop && !load_valid && from_ir;
 wire count_hold_free=idle_no_control &&
     ((stop && idle_stop_phase) || (phase[RELEASE] && terminal));
 wire count_update=active_reset || (!fault && (count_hold_free || count_begin));
"""
    assert text.count('count_clear')==1
    patch(p,(old,new.replace('\n',eol)))

def generate(key,root,compact=True):
    b=root/key
    copytree(BOARDS[key],b,dirs_exist_ok=True)
    if key=='jbk':
        # Switch the receiver and the matching ARM column selector together.
        copyfile(JAPAN/'sink-program.hex',b/'sink-program.hex')
    if compact:count_enable(b)
    p=b/'nes_chr_snapshot.sv'
    # Use the actual pattern SRAM write strobe (invalid). chr_changed is
    # tied off on this layout, not a reliable source of write information.
    patch(p,(' assign clean_pages=0;', ''' // 2234 aliases each page across 8 KiB, as does the ARM resident key.
 // Only a matching retire can expose pending_clean to the next start.
 // Discard forgets all receipts. The mask in this header stays frozen
 // through export, even when live PPU writes resume after collection.
 reg [7:0] pending_clean,receipt;
 assign clean_pages=receipt;
 always @(posedge clk)begin
   if(reset || discard)begin pending_clean<=0;receipt<=0;end
   else if(start && can_start)begin
     receipt<=pending_clean;
     pending_clean<=8'hff;
   end else if(invalid)pending_clean[changed_group[5:3]]<=0;
 end'''))
    assert 'assign can_start=!reset && !held && stable;' in p.read_text()
    mem=(b/'nes_checkpoint_memory.sv').read_text()
    for x in ['assign stable=valid && !changed && phase==0;', 'assign invalid=changed;',
              'assign changed_group=ppu_address[12:7];','wire [13:0] ppu_address=service_cycle ? service_address : ppumem_addr[12:0];']:
        assert x in mem,x
    return b

if __name__=='__main__':
    for k in sys.argv[1:] or BOARDS:print(generate(k,OUT/'jbr/trial02'))
