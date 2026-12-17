# SPDX-License-Identifier: MIT
"""Build a capture-time row spool using the scratch SRAM pins of 1188."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import ROOT, QUARTUS, replace


def stage(src,dst):
    shutil.copytree(src,dst)
    shutil.copy(ROOT/"src/nes/rtl/nes_row_spool1189.sv",dst)
    with (dst/"board.qsf").open("a") as f:
        print("set_global_assignment -name SYSTEMVERILOG_FILE nes_row_spool1189.sv",file=f)
    def edit(name,*pairs):replace(dst/(name+".sv"),pairs)
    # Use the collector's already validated copy strobe; native query addresses
    # return to their original mux. No consumer ever rereads these source cells.
    for mod in ("nes_native_compact181","nes_native_capture201","nes_native_frame201","nes_live_joint"):
        edit(mod,("output wire port_available,input wire cell_we,input wire [10:0] cell_addr",
                  "output wire port_available,cell_we,output wire [10:0] cell_addr"))
    edit("nes_native_compact181",
         ("assign raw_cell=map_q;","assign cell_we=copy_busy && !release_scene && !reset;assign cell_addr=copy_base+copy_column;assign raw_cell=previous_value;"),
         ("cell_we && port_available ? cell_addr : owned ?", "owned ?"))
    edit("nes_sink_bridge165",
         ("input wire port_available,output wire cell_we,output wire [10:0] cell_addr","input wire port_available,cell_we,input wire [10:0] cell_addr"),
         (".source_alive(held && eligible && !cap_begin1187),.source_gen(snap_gen)",".begin_frame(cap_begin1187),.next_gen(cap_gen1187+16'd1),.capture_done(cap_done1187 && !was_done),.capture_groups(cap_groups1187)"),
         ("if(cap_begin1187)held<=0;","// A later capture may use the original RAM immediately."))
    c=dst/"nes_row_cart1187.sv"
    s=c.read_text()
    a=s.index(" reg [5:0] columns");b=s.index(" wire reset_path",a)
    prev=s[s.index(" wire start="):s.index(" wire req,change")]
    port=s[s.index(" nes_capture_port1188 port"):s.index(" nes_row_scan1188 scanner")]
    recv=s[s.index("     if(state==RECEIVE)begin"):s.index("     end else if(state==SCAN)")]
    split=recv[:recv.index("       if(sealed)")]
    split=split.replace("if(state==RECEIVE)","if(accept_state)").replace("         owner<=gen;","         if(state==RECEIVE)owner<=gen;")
    edit("nes_row_cart1187",
        ("input wire raw_clk,source_alive,port_available,fatal_binding,input wire [15:0] source_gen,output wire cell_we,output wire [10:0] cell_addr",
         "input wire raw_clk,begin_frame,port_available,fatal_binding,input wire [15:0] next_gen,input wire capture_done,input wire [5:0] capture_groups,input wire cell_we,input wire [10:0] cell_addr"),
        (s[a:b]," wire [4:0] gid;wire [10:0] ci;wire [15:0] cq;\n"),
        ("assign packet_ready=state==RECEIVE && !sealed;","localparam WAIT_CLOSE=6;wire accept_state=state<=MATCH || state==WAIT_CLOSE;\n assign packet_ready=accept_state && !sealed;"),
        (prev,""" wire spool_ok,spool_bad,collision,wr,wr_done;wire [7:0] wd;wire [15:0] wa;
 wire [15:0] inspect_gen=state==RECEIVE?snapshot_gen:owner;
 wire [5:0] col;
 wire start=state==RECEIVE && snapshot_valid && !snapshot_rejected && !fatal_binding && spool_ok &&
   hist_valid==3 && hist_gen[snapshot_gen[0]]==snapshot_gen-16'd2 &&
   hist_gen[!snapshot_gen[0]]==snapshot_gen-16'd1 &&
   (!(put||last) || gen==snapshot_gen) && ((count==0 && lane==0 && !sealed) || owner==snapshot_gen);
"""),
        ("put && state==RECEIVE && lane==2","put && accept_state && lane==2"),
        ("wire invalid_source=!cells_closed && (snapshot_rejected || !snapshot_valid || snapshot_gen!=owner);",
         "wire invalid_source=collision || spool_bad || (snapshot_rejected && snapshot_gen==owner);"),
        (port,""" nes_row_spool1189 spool(.clk(clk),.raw_clk(raw_clk),.reset(reset_path),.begin_frame(begin_frame),.next_gen(next_gen),.capture_done(capture_done),.capture_groups(capture_groups),
   .cell_we(cell_we),.cell_addr(cell_addr),.cell_word(raw_cell),.group_we(group_we),.group_addr(group_addr),.column(column),
   .write_req(wr),.write_done(wr_done),.write_data(wd),.write_addr(wa),.inspect_gen(inspect_gen),.groups(groups),
   .inspect_group(gid),.first_col(col),.complete(spool_ok),.failed(spool_bad),.collision(collision));
 reg upper;reg [7:0] low_byte;
 assign cell_error=0;
 assign cq={ram_data,low_byte};
"""),
        (".first_column(columns[gid])",".first_column(col)"),
        ("reg [1:0] mem_client,bind_part;","reg [2:0] mem_client;reg [1:0] bind_part;"),
        (" assign scan_grant=", """ assign wr_done=mem_done && mem_client==4;
 assign cell_ready=mem_done && mem_client==5 && upper;
 always @(posedge clk)begin
   if(reset_path || state!=SCAN)upper<=0;
   else if(mem_done && mem_client==5)begin low_byte<=ram_data;upper<=!upper;end
 end
 assign scan_grant="""),
        ("     end else if(plan_valid)begin","     end else if(wr)begin mem_client<=4;writing<=1;ma<=wa;md<=wd;mem_phase<=1;\n     end else if(plan_valid)begin"),
        ("     end else if(req)begin","     end else if(cell_want)begin mem_client<=5;writing<=0;ma<={3'b110,owner[0],ci,upper};mem_phase<=1;\n     end else if(req)begin"),
        ("cells_closed && done && !bad && matched==count && state==SCAN",
         "!invalid_source && !put && !last && cells_closed && sealed && !packet_bad && !bad && matched==count && ((done && state==SCAN) || state==WAIT_CLOSE)"),
        (recv,split+"""     end
     if(state==RECEIVE)begin
       if(start)begin state<=SCAN;owner<=snapshot_gen;matched<=0;end
       else if(sealed && (snapshot_rejected || spool_bad || hist_valid!=3 || (snapshot_valid && snapshot_gen!=owner) ||
              hist_gen[owner[0]]!=owner-16'd2 || hist_gen[!owner[0]]!=owner-16'd1))state<=RECOVER;
"""),
        ("else if(done)state<=matched==count?DISPLAY:RECOVER;","else if(done)state<=!sealed?WAIT_CLOSE:matched==count?DISPLAY:RECOVER;"),
        ("|| idx>=count)state<=RECOVER;","|| (sealed && idx>=count))state<=RECOVER;\n       else if(idx>=count)settled<=0;"),
        ("     end else if(state==DISPLAY &&", """     end else if(state==WAIT_CLOSE)begin
       if(fatal_binding || conflict || invalid_source)state<=RECOVER;
       else if(sealed)state<=matched==count?DISPLAY:RECOVER;
     end else if(state==DISPLAY &&"""),
        ("   end\n end\nendmodule","""     // A concurrent malformed E1 must win over a scanner state transition.
     if(accept_state && ((put && (sealed || count>=128 || ((state!=RECEIVE || count!=0) && gen!=owner))) ||
        (last && (lane!=0 || ordinal!=first || sealed || packet_bad || ((state!=RECEIVE || count!=0) && gen!=owner)))))begin
       state<=RECOVER;full_error<=1;
     end
   end
 end
endmodule"""))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="row1189-") as tmp:
        wd=Path(tmp)/"board";stage(a.source,wd);shutil.copytree(wd,a.out/"inputs")
        with (a.out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],cwd=wd,stdout=log,stderr=subprocess.STDOUT).returncode
        if (wd/"output_files").exists():shutil.copytree(wd/"output_files",a.out/"output_files")
        raise SystemExit(rc)
