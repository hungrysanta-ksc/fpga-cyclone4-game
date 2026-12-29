# SPDX-License-Identifier: MIT
"""Allow the next capture to share the frozen JBK pattern store."""
from shutil import copytree
from jbr1451_board import patch
from board_cart1452 import OUT as OLD

OUT=OLD.parent/'nes-window1454'
BASE=OLD/'jbr/trial02/jbk'


def generate(root=OUT/'jbr/share'):
    b=root/'jbk'
    copytree(BASE,b,dirs_exist_ok=True)
    patch(b/'nes_live_joint.sv',
          ('wire capture_begin611,snapshot_ready,snapshot_conflict;',
           'wire capture_begin611,snapshot_ready,snapshot_conflict,display_owned;'),
          ('.retire(retire_commit204 && retire_permitted204),.start_gen(native_generation+16\'d1),.retire_gen(retire_gen204),',
           '.release_capture(native_release_frame),.display_owned(display_owned),.display_gen(captured_gen204),'),
          ('.waiting_display(),.lease_fault(lease_fault204)', '.waiting_display(display_owned),.lease_fault(lease_fault204)'))
    patch(b/'nes_chr_snapshot.sv',
          ('collecting, discard, retire,','collecting, discard, release_capture, display_owned,'),
          ('input wire [15:0] start_gen, retire_gen,','input wire [15:0] display_gen,'),
          ('output reg held,input','output wire held,input'),
          (''' reg [15:0] owner;
 // 2234 aliases each page across 8 KiB, as does the ARM resident key.
 // Only a matching retire can expose pending_clean to the next start.
 // Discard forgets all receipts. The mask in this header stays frozen
 // through export, even when live PPU writes resume after collection.''',
           ''' // A good export transfers the hold to the registered display lease
 // on the same edge. Only its generation can issue pattern reads.
 // A second capture may freeze the SAME bytes while that lease is
 // outstanding. "stable" goes low on the very first live write and
 // cannot return until the shadow copy is current and both holds end.
 // Discard releases only this capture. Retire releases only the display.
 reg capture_owned;
 assign held=capture_owned || display_owned;
 // 2234 aliases each page across 8 KiB. Do not clear a newer receipt
 // when the previous display retires, even on the same clock as start.'''),
          ('assign can_start=!reset && !held && stable;',
           'assign can_start=!reset && !capture_owned && stable;'),
          ('!cancel && held && idle && grant','!cancel && display_owned && idle && grant'),
          ('held<=0;owner<=0;conflict<=0;','capture_owned<=0;conflict<=0;'),
          ('if(held && collecting && invalid)','if(capture_owned && collecting && invalid)'),
          ('begin held<=1;owner<=start_gen;conflict<=0;end','begin capture_owned<=1;conflict<=0;end'),
          ('if(discard || (retire && retire_gen==owner))begin held<=0;conflict<=0;end',
           'if(discard || release_capture)begin capture_owned<=0;conflict<=0;end'),
          ('error<=read_gen!=owner;', 'error<=read_gen!=display_gen;'))
    return b


if __name__=='__main__':print(generate())
