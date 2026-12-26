# SPDX-License-Identifier: MIT
"""Begin geometry during the previous reader's lease. Never expose a partial CHR copy."""
from arm_fps1382 import OUT as CONTROL, RTL, REPO, NAME, edit, shutil, sys
from prepare_fps1379 import TREE
from arm_fps1384 import OUT as LAST
OUT=LAST.parent/'nes-window1385'
BASE=CONTROL/'map15'

def board(src):
    # A late join is rejected via the existing geometry check. During
    # collection only a real collision may cancel the current collector.
    edit(src/'nes_live_joint.sv',
        ('wire capture_begin611,snapshot_ready,snapshot_conflict;', 'wire capture_begin611,snapshot_ready,snapshot_conflict,refill1385;'),
        ('.can_start(snapshot_ready)', '.deferred(refill1385),.can_start(snapshot_ready)'),
        ('.snapshot_conflict(snapshot_conflict)', '.snapshot_conflict(snapshot_conflict || (refill1385 && !native_active))'),
        ('release1035<=!reset && native_release_frame;', 'release1035<=!reset && plan_closed204 && retire_permitted204;'))
    edit(src/'nes_chr_snapshot.sv',
        ('output reg frame_unchanged,','output reg deferred,output reg frame_unchanged,'),
        ('(!held || borrow) && clean','(held ? borrow : clean) && !deferred'),
        ('conflict<=0;modified<=1;', 'deferred<=0;conflict<=0;modified<=1;'),
        ('if(changed)begin\n       if(!mirror)', '''if(changed && deferred)conflict<=1;
     if(changed)begin
       if(!mirror)'''),
        ('begin copying<=0;clean<=1;valid_scan<=0;end','''begin
           copying<=0;clean<=1;valid_scan<=0;
           if(deferred)begin held<=1;deferred<=0;end
         end'''),
        ('frame_unchanged<=held || !modified;', '''frame_unchanged<=clean && (held || !modified);
       deferred<=!clean;'''),
        ('held<=0;conflict<=0;','deferred<=0;held<=0;conflict<=0;'),
        ('if(held && (!clean || changed))begin copying<=1;valid_scan<=0;prior<=0;end\n     end','''if(held && (!clean || changed))begin copying<=1;valid_scan<=0;prior<=0;end
     end
     // Old E9 remains readable until its checked END and reader drain.
     // No 2nd lease or new tile access is possible until export COMMIT.
     if(SHARE_CLEAN && retire && display_valid && retire_gen==display_gen && held &&
        (deferred || (start && can_start && !clean)))begin
       held<=0;prior<=0;copying<=1;valid_scan<=0;
     end'''))
    # The normal first D2 is still offer->read, the third is start->offer.
    # Use the second for signed distance from the previous drained END.
    edit(src/'nes_native_spi165.sv',('.source_start(source_start)', '.commit(ack_valid&&ack_ready),.source_start(source_start)'))
    edit(src/'nes_input_times1035.sv',
        ('input wire clk,reset,phase','input wire commit,clk,reset,phase'),
        ('if(released)begin state<=RELEASED;age<=0;to_start<=127;to_offer<=127;end','''if(commit)begin state<=NONE;age<=0;end
   else if(released && state==NONE && !started)begin state<=RELEASED;age<=0;end'''),
        ("to_start<=state==RELEASED?age:7'd127;", """to_start<=released ? 7'd0 : state==RELEASED ? (age[6]?7'd63:age) : 7'd127;"""),
        ('if(pop)begin',"""if(released && state==CAPTURING && !started && to_start==127)
     to_start<={1'b1,age[6]?6'd63:age[5:0]};
   if(pop)begin"""))

def prepare(root):
    for rel in (TREE,'shared/191','shared/sh2u'):
        shutil.copytree(RTL/rel,root/rel)
        board(root/rel)
if __name__=='__main__':prepare(OUT/sys.argv[1])
