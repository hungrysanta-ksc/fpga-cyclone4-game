# SPDX-License-Identifier: MIT
"""Key fragments by evaluated primary OAM identity, observe rejected scenes at STOP."""
from shutil import copytree
from prepare_cart1137 import primary_oam
from prepare_boards1311 import edit
from package_fps1473 import inherited as previous,OUT as BASE
OUT=BASE.parent/'nes-window1474'


def inherited(k):
    if k in ('f7u','vrc6'):
        return BASE/k/('fit2' if k=='f7u' else 'fit7')/'inputs'
    return previous(k)


def history(root):
    # Two previously reserved 9-bit fields hold high generation and patch
    # errors. Bits 60:59 distinguish this V47 extension from the old 511s.
    edit(root/'nes_live_joint.sv',
        ('nes_reject_witness180 witness(', 'wire [7:0] patch1474;\nnes_reject_witness180 witness('),
        ('.patch_errors(),','.patch_errors(patch1474),'),
        ('.final_errors(native_errors),','.final_errors(native_errors),.patch1474(patch1474),'))
    edit(root/'nes_reject_witness180.sv',
        ('input wire [15:0] generation,','input wire [15:0] generation,input wire [7:0] patch1474,'),
        ("9'd511,9'd511","2'b10,generation[15:8],patch1474"),
        ('new_owner && armed &&','new_owner &&'),
        ('else if(armed)previous_bad<=1;', 'else previous_bad<=1;'),
        ('first rejected owned geometry after valid','first rejected owned geometry'))
    edit(root/'nes_run_observer134.sv',
        ("assign pad_page=56'd0,history_page157=56'd0;", """assign pad_page=56'd0;
 nes_ppu_history157 history1474(.clk(clk),.reset(reset),.active(!core_reset),
  .freeze(fault_trigger),.sample_enable(history_enable180),.sample(history_sample157),
  .command(command),.page(history_page157));"""))
    edit(root/'nes_ppu_history157.sv',
        ('reg stopped,fault_seen;', 'reg stopped,fault_seen,running;'),
        ('stopped<=0;fault_seen<=0;end', 'stopped<=0;fault_seen<=0;running<=0;end'),
        ('   if(active && sample_enable && !stopped)begin', '''   // Keep the ring across STOP. A subsequent RUN (quick load)
   // gets its own logical head. No frame can seal on the reset-release edge.
   running<=active;
   if(active && !running)begin next_slot<=0;count<=0;stopped<=0;fault_seen<=0;end
   else begin
   if(active && sample_enable && !stopped)begin'''),
        ('else if(count!=0 && !active)stopped<=1;', 'else if(count!=0 && !active)stopped<=1;\n   end'))


def prepare(key='v47'):
    root=OUT/'active'/key
    copytree(inherited(key),root)
    primary_oam(root)
    history(root)
    with (root/'board.sdc').open('a',newline='\n') as f:
        f.write('\nset_max_delay 18.0 -from [all_registers] -to [get_ports {ROM_ADDR*}]\n')


def compact():
    # As for VRC6, share immutable epoch and shift SPI snapshots. This
    # collector has a real history so its page MSB can be either value.
    from unittest.mock import patch
    import board_fps1473 as prior
    class Paths:
        def __truediv__(self,name):
            return OUT/name.replace('/vrc6','/v47')
    with patch.object(prior,'OUT',Paths()):
        prior.shared('v47')
        prior.shift()
        prior.hold()
    edit(OUT/'hold/v47/nes_run_observer134.sv',
         ('if(pad_pending[1])prior_msb<=0;',
          "if(pad_pending[1])prior_msb<=(command==8'h77 || command[7:5]==3'b101) && history_page157[55];"))


if __name__=='__main__':
    prepare()
    compact()
