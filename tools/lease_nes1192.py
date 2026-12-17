# SPDX-License-Identifier: MIT
"""Stage the one-deep capture handoff on the selected 1191 board."""
from pathlib import Path
from build_nes_verify1183 import replace


def stage_lease(destination):
    directory = Path(destination)
    replace(directory / "nes_capture_lease201.sv", [
        ("output reg waiting_display,output reg fault", "output reg pending_export,waiting_display,output reg fault"),
        ("wire bad_retire=", """// capture_epoch/generation hold the pending successor until old EA.
 wire good_release=capturing&&frame_owned&&generation_ok&&capture_ok;
 wire successor=waiting_display&&commit&&good_release&&!pending_export&&
                capture_generation==captured_generation+16'd1;
 wire bad_retire="""),
        ("capturing<=0;waiting_display<=0;fault<=0;", "capturing<=0;pending_export<=0;waiting_display<=0;fault<=0;"),
        ("if(capturing||!immutable)", "if(capturing||pending_export||!immutable)"),
        ("""if(!export_permitted||!capturing||!frame_owned||!generation_ok)fault<=1;
    else if(commit)begin waiting_display<=1;captured_epoch<=capture_epoch;captured_generation<=capture_generation;end""",
         """if(!good_release||(!export_permitted&&!successor))fault<=1;
    else if(successor)pending_export<=1;
    else if(commit)begin waiting_display<=1;captured_epoch<=capture_epoch;captured_generation<=capture_generation;end"""),
        ("if(retire_commit&&!bad_retire)waiting_display<=0;", """if(retire_commit&&!bad_retire)begin
    waiting_display<=pending_export||successor;
    if(pending_export||successor)begin
     captured_epoch<=capture_epoch;captured_generation<=capture_generation;
    end
    pending_export<=0;
   end"""),
    ])
    replace(directory / "nes_native_capture201.sv", [
        ("export_permitted,waiting_display,lease_fault", "export_permitted,waiting_display,pending_export,lease_fault"),
        (".waiting_display(waiting_display),.fault", ".waiting_display(waiting_display),.pending_export(pending_export),.fault"),
    ])
    replace(directory / "nes_native_export203.sv", [
        ("if(discard_permitted)begin detached<=1;release_frame<=1;end",
         "// END is queued after all source reads. ARM D3 still follows the preceding EA.\n      detached<=1;release_frame<=1;"),
    ])
    replace(directory / "nes_live_joint.sv", [
        ("wire lease204=raw_lease1190 && !input_detached1190;", "wire lease204,pending_export1192,old_display1192;"),
        ("retire_commit204,reader_drained204,plan_closed204;", """retire_commit204,reader_drained204,plan_closed204;
assign old_display1192=pending_export1192||(export_release204&&!export_permitted204);
assign lease204=raw_lease1190&&(!input_detached1190||old_display1192);"""),
        ("reader_drained204 && !input_detached1190","reader_drained204 && (!input_detached1190||old_display1192)"),
        (".waiting_display(),.lease_fault", ".waiting_display(),.pending_export(pending_export1192),.lease_fault"),
        ("cycle!=257 || !hold_core","cycle!=257 || (!hold_core&&!pending_export1192)"),
        ("(input_detached1190||export_permitted204)", "((input_detached1190&&!old_display1192)||export_permitted204)"),
    ])


def stage_collector1192(destination):
    """The collector only reads local geometry; tile192 still owns its ROM port."""
    replace(Path(destination) / "nes_live_joint.sv", [
        (".start_permitted(export_permitted204||reader_drained204)",
         ".start_permitted(export_permitted204||(lease204&&!pending_export1192))"),
    ])
