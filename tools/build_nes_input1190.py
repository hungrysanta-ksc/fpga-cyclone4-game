# SPDX-License-Identifier: MIT
"""Stage the native input queue and early collector return on the 1189 board."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import ROOT, QUARTUS, replace


def stage(source, dst):
    shutil.copytree(source, dst)
    shutil.copy(ROOT/"src/nes/rtl/nes_native_queue1190.sv",dst)
    with (dst/"board.qsf").open("a") as f:
        print("set_global_assignment -name SYSTEMVERILOG_FILE nes_native_queue1190.sv",file=f)
    replace(dst/"nes_native_export203.sv",[
        (" input wire clk,reset,enable,start_permitted,discard_permitted,",
         " output reg detached,input wire cancel,\n input wire clk,reset,enable,start_permitted,discard_permitted,"),
        ("wire live=lease_ok&&enable&&cycles<MAX_CYCLES&&!reset;",
         "wire live=((lease_ok&&enable)||detached)&&!cancel&&cycles<MAX_CYCLES&&!reset;"),
        ("state<=ABORT;release_frame<=1;", "state<=ABORT;release_frame<=!detached;"),
        ("if(reset)begin state<=IDLE;", "if(reset)begin detached<=0;state<=IDLE;"),
        ("ENDING:if(tx_ready)state<=WAIT_ACK;", """ENDING:if(tx_ready)begin
      state<=WAIT_ACK;
      if(discard_permitted)begin detached<=1;release_frame<=1;end
    end"""),
        ("COMMIT:if(tx_ready)begin release_frame<=1;state<=DRAIN;end",
         "COMMIT:if(tx_ready)begin release_frame<=!detached;detached<=0;state<=DRAIN;end"),
        ("DRAIN:if((!frame_owned||frame_generation!=generation))","DRAIN:if(!detached && (!frame_owned||frame_generation!=generation))")])
    replace(dst/"nes_live_joint.sv",[
        ("wire lease204,lease_fault204,", """wire input_detached1190,raw_lease1190,raw_fault1190;
wire lease204=raw_lease1190 && !input_detached1190;
wire lease_fault204=raw_fault1190 || (input_detached1190 && native_export_error!=0);
wire """),
        (".lease_valid(lease204),.retire_permitted(retire_permitted204),.export_permitted(export_permitted204),.waiting_display(),.lease_fault(lease_fault204)",
         ".lease_valid(raw_lease1190),.retire_permitted(retire_permitted204),.export_permitted(export_permitted204),.waiting_display(),.lease_fault(raw_fault1190)"),
        (".export_error(native_export_error),.reader_drained(reader_drained204)",".export_error(native_export_error),.reader_drained(reader_drained204 && !input_detached1190)"),
        ("native_export(\n", "native_export(.detached(input_detached1190),.cancel(rom_fault||direct_nes_fault204||raw_fault1190),\n"),
        ("native_ack_data[16]&&export_permitted204","native_ack_data[16]&&(input_detached1190||export_permitted204)"),
        ("nes_native_mailbox165 #(.WIDTH(96)) native_records","nes_native_queue1190 native_records")])
    # A stalled host can let the following capture replace the bridge's one
    # snapshot descriptor. An older END already associated with the request
    # must fall back to full refresh instead of waiting for that descriptor.
    replace(dst/"nes_sink_bridge165.sv",[
        (".snapshot_rejected(bad_sync[1] ||", """.snapshot_rejected(bad_sync[1] ||
      (seen_sync[1] && end_seen && end_gen==requested && snap_gen==requested+16'd1) ||""")])
    # D3 may confirm only the END actually read and popped by this host.
    replace(dst/"nes_native_spi165.sv",[
        ("reg terminal;", "reg terminal,end_block,prepared;reg [15:0] end_generation;"),
        ("used<=0;has_header<=0;cell_tail<=0;", "prepared<=0;end_block<=0;end_generation<=0;used<=0;has_header<=0;cell_tail<=0;"),
        ("if(take_cell)begin\n    cell_upper", "if(take_cell)begin\n    end_block<=0;cell_upper"),
        ("terminal<=record_data[95:93]==7 && record_data[76:64]!=0", """end_block<=record_data[95:93]==7 && record_data[76:64]==1;
     if(record_data[95:93]==7 && record_data[76:64]==1)end_generation<=record_data[92:77];
     terminal<=record_data[95:93]==7 && record_data[76:64]!=0"""),
        ("else begin cells<=0;has_header<=0;sealed<=0;read_seen<=0;", "else begin prepared<=end_block;end_block<=0;cells<=0;has_header<=0;sealed<=0;read_seen<=0;"),
        ("8'hd3:if(ack_valid)fault<=1;", "8'hd3:if(ack_valid || !prepared || end_generation!=offset[15:0])fault<=1;"),
        ("else begin ack_valid<=1;ack_accept<=arg;", "else begin prepared<=0;ack_valid<=1;ack_accept<=arg;")])
    # Only exceptions for the removed 96-bit mailbox are obsolete.
    for name in ("cdc181.sdc","cdc576.sdc"):
        cdc=dst/name
        cdc.write_bytes("".join(line for line in cdc.read_text().splitlines(True)
                            if "nes_native_mailbox165:native_records|" not in line).encode())
    with (dst/"board.sdc").open("a") as f:
        for src,first,period in (("wgray","ws1",45.454),("rgray","rs1",11.904)):
            for i in range(12):
                root="nes_live_joint:core|nes_native_queue1190:native_records|"
                path=f"-from [cdc181_exact {{{root}{src}[{i}]}}] -to [cdc181_exact {{{root}{first}[{i}]}}]"
                print(f"set_max_delay {period} {path}",file=f)
                print(f"set_false_path -hold {path}",file=f)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="input1190-") as temp:
        wd=Path(temp)/"board";stage(a.source,wd);shutil.copytree(wd,a.out/"inputs")
        with (a.out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],cwd=wd,stdout=log,stderr=subprocess.STDOUT).returncode
        if (wd/"output_files").is_dir():shutil.copytree(wd/"output_files",a.out/"output_files")
        raise SystemExit(rc)
