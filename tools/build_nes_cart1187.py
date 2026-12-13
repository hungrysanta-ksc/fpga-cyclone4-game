# SPDX-License-Identifier: MIT
from pathlib import Path
import argparse
import shutil
import tempfile
import subprocess
from build_nes_verify1183 import ROOT,QUARTUS,replace

CELLS="output wire cell_we,output wire [10:0] cell_addr,output wire [15:0] raw_cell,output wire group_we,output wire [4:0] group_addr,"
TAPS=CELLS+"output wire [5:0] column1187,"
TILE="output wire binding1187,ending1187,output wire [15:0] binding_gen,output wire [13:0] binding_tag,output wire [9:0] binding_slot,output wire unsupported1187,"
SNAP="output wire cap_begin1187,cap_done1187,output wire [15:0] cap_gen1187,output wire [5:0] cap_groups1187,output wire cap_ok1187,"
PORTS=TAPS+TILE+SNAP


def names(ports):
    import re
    return re.findall(r"(\w+),",ports)


def forward(ports):
    return "".join(f".{s}({s})," for s in names(ports))


def stage(src,dst):
    shutil.copytree(src,dst)
    for name in ("nes_row_cart1187","nes_row_scan1187"):
        shutil.copy(ROOT/"src/nes/rtl"/(name+".sv"),dst)
        with (dst/"board.qsf").open("a") as f:print("set_global_assignment -name SYSTEMVERILOG_FILE",name+".sv",file=f)
    def edit(file,*pairs): replace(dst/(file+".sv"),pairs)
    def expose(file,ports,instance=None,sub=None):
        pairs=[("module "+file+"(","module "+file+"("+ports)]
        if instance:pairs.append((instance,instance+forward(sub or ports)))
        edit(file,*pairs)
    expose("nes_native_compact181",CELLS)
    edit("nes_native_compact181",(" wire [5:0] next_column=", """ assign cell_we=copy_busy && !reset && !release_scene;
 assign cell_addr=copy_base+copy_column;assign raw_cell=previous_value;
 assign group_we=commit_row && changed && !row_patched && !empty_row && selected_group<32;
 assign group_addr=selected_group[4:0];
 wire [5:0] next_column="""))
    edit("nes_native_raster181",("module nes_native_raster181(","module nes_native_raster181(output wire [5:0] column1187,"),
         (" reg copy_gray;"," assign column1187={line_v[10],line_v[4:0]};\n reg copy_gray;"))
    edit("nes_native_frame201",("parameter TILE_QUERY=1)(","parameter TILE_QUERY=1)("+TAPS),
         ("compact(\n","compact("+forward(CELLS)+"\n"),("raster(\n","raster(.column1187(column1187),\n"))
    expose("nes_native_capture201",TAPS)  # frame uses .*
    expose("nes_direct206",TILE)
    edit("nes_direct206",(" nes_plan_batch206 ", """ assign binding1187=td && pk==0;
 assign ending1187=ev && er;
 assign binding_gen=ending1187?eg:pg;assign binding_tag=tag;assign binding_slot=slot;
 assign unsupported1187=binding1187 && (altmask!=0 || rows!=48'hff6b646d2240 || mask!=255 || slot==0 || slot>=256);
 nes_plan_batch206 """.replace("ff6b646d2240",f"{sum((i//2)<<(3*i) for i in range(16)):012x}")))
    edit("nes_live_joint",("module nes_live_joint(","module nes_live_joint("+PORTS),
         ("native_frame(\n","native_frame("+forward(TAPS)+"\n"),
         ("nes_direct206 direct_path(","nes_direct206 direct_path("+forward(TILE)),
         ("nes_direct206 direct_path", """assign cap_begin1187=capture_begin611;assign cap_done1187=native_frame_owned && native_geometry_valid;
assign cap_ok1187=native_exception_count==0 && native_palette_count==1 && native_group_count>0;
assign cap_gen1187=native_generation;assign cap_groups1187=native_group_count;
nes_direct206 direct_path"""))
    top="fxpak_nes_screen137_top"
    edit(top,(" nes_live_joint core("," "+PORTS.replace("output wire","wire").replace(",wire",";wire").rstrip(",")+";\n nes_live_joint core("+forward(PORTS)),
         ("nes_sink_bridge165 sink(","nes_sink_bridge165 sink("+forward(PORTS)+".raw_clk(SNES_SYSCLK),.ram_addr(RAM_ADDR),.ram_data(RAM_DATA),.soen(RAM_OE),.swen(RAM_WE),"),
         (" assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;",""))
    spi="nes_sink_spi165"
    edit(spi,("output wire put1186","output reg close1187,output wire put1186"),
         (" wire [8:0] expected_length={1'b0,payload_size}+9'd16;",""),
         (" reg map1186,"," wire [8:0] expected_length={1'b0,payload_size}+9'd16;\n reg map1186,"),
         ("payload_size==128 && byte_count==147","payload_size<=240 && byte_count==expected_length+3"),
         ("byte_count<=144","byte_count<=expected_length"),
         ("1:map1186<=", "16:close1187<=incoming==1;\n       1:map1186<="))
    bridge=dst/"nes_sink_bridge165.sv"
    original=bridge.read_text()
    a=original.index(" nes_cart_delta1186 delta(");b=original.index(" nes_sink_spi165 endpoint(",a)
    replace(bridge,[("module nes_sink_bridge165(","module nes_sink_bridge165("+PORTS.replace("output wire","input wire")+"input wire raw_clk,output wire [18:0] ram_addr,inout wire [7:0] ram_data,output wire soen,swen,"),
      (original[a:b],""" wire close1187,bv,br,src_ready;wire [41:0] message;
 reg raw_bad,was_done,held,seen,eligible;reg [15:0] snap_gen;reg [5:0] snap_groups;
 always @(posedge raw_clk)begin
   was_done<=cap_done1187;
   if(session_reset || stop || fault)begin raw_bad<=0;held<=0;seen<=0;eligible<=0;end
   else begin
     if(cap_begin1187)held<=0;
     if(cap_done1187 && !was_done)begin seen<=1;held<=1;eligible<=cap_ok1187;snap_gen<=cap_gen1187;snap_groups<=cap_groups1187;end
     if(unsupported1187 || ((binding1187||ending1187) && !src_ready))raw_bad<=1;
   end
 end
 nes_native_mailbox165 #(.WIDTH(42)) row_binding(.src_clk(raw_clk),.dst_clk(clk),.reset(session_reset||stop||fault),
   .src_valid(binding1187||ending1187),.src_ready(src_ready),.src_data({ending1187,1'b0,binding_gen,binding_slot,binding_tag}),
   .dst_valid(bv),.dst_ready(br),.dst_data(message));
 reg [1:0] live_sync,bad_sync,seen_sync;wire [15:0] requested;reg end_seen;reg [15:0] end_gen;
 always @(posedge clk)begin
   seen_sync<={seen_sync[0],seen};live_sync<={live_sync[0],held};bad_sync<={bad_sync[0],raw_bad};
   if(session_reset||stop||fault)end_seen<=0;
   else if(bv && message[41])begin end_seen<=1;end_gen<=message[39:24];end
 end
 wire bind_done;assign br=message[41]||bind_done;

 nes_row_cart1187 delta(.clk(clk),.reset(session_reset),.stop(stop||fault),.raw_clk(raw_clk),
   .cell_we(cell_we),.cell_addr(cell_addr),.raw_cell(raw_cell),.group_we(group_we),.group_addr(group_addr),.column(column1187),
   .request_gen(requested),.snapshot_rejected(bad_sync[1] || (seen_sync[1] && snap_gen==requested && (!live_sync[1] || !eligible))),
   .snapshot_valid(live_sync[1] && eligible && !bad_sync[1] && end_seen && snap_gen==end_gen),.snapshot_gen(snap_gen),.groups(snap_groups),
   .plan_valid(bv && !message[41]),.plan_gen(message[39:24]),.plan_slot(message[23:14]),.plan_tag(message[13:0]),.plan_take(bind_done),
   .put(put1186),.din(data1186),.last(finish1186),.close_packet(close1187),.gen(owner1186),.ordinal(ordinal1186),.abort_packet(abort1186),
   .final_ack(tr_retired && tr_op==3),.ack_gen(tr_gen),.full_write(verify_we),.full_addr(verify_addr),.full_data(verify_data),
   .full_reference(full_ref),.win(sampled_bus[18:8]),.dout(value1186),.ram_addr(ram_addr),.ram_data(ram_data),.oe_n(soen),.we_n(swen),.packet_ready(accepting1186),.released(),.fallback());
"""),(" wire verify_we;"," wire full_ref,verify_we;"),
      ("nes_sink_spi165 endpoint(","nes_sink_spi165 endpoint(.close1187(close1187),"),
      ("nes_sink_bus165 bus(","nes_sink_bus165 bus(.full_ref(full_ref),")])
    edit("nes_sink_bus165",("module nes_sink_bus165(","module nes_sink_bus165(output wire full_ref,"),
         (" assign verify_we="," assign full_ref=address_previous[12];\n assign verify_we="),
         ("address_previous[23:12]==12'h412","address_previous[23:13]==11'h209"),
         ("address[23:12]==12'h412","address[23:13]==11'h209"))


def main():
    p=argparse.ArgumentParser();p.add_argument("src",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();a.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="row1187-") as tmp:
        wd=Path(tmp)/"board";stage(a.src,wd);shutil.copytree(wd,a.out/"inputs")
        with (a.out/"compile.log").open("wb") as log:
            cp=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],cwd=wd,stdout=log,stderr=subprocess.STDOUT)
        if (wd/"output_files").exists():shutil.copytree(wd/"output_files",a.out/"output_files")
        return cp.returncode

if __name__=="__main__":raise SystemExit(main())
