# SPDX-License-Identifier: MIT
"""Full EP4CE15 board with the collector-connected shared map aperture."""
from pathlib import Path
import argparse
import shutil
import subprocess
import tempfile
from build_nes_verify1183 import QUARTUS, ROOT, replace

P=ROOT.parent/"probes"
SOURCE=P/"nes-board1194/fit08/inputs"
MODULES=["nes_split1204","nes_stream1206","nes_window1207","nes_port1207"]


def stage(b):
    shutil.copytree(SOURCE,b)
    with (b/"board.qsf").open("a") as qsf:
        for module in MODULES:
            shutil.copy(ROOT/f"src/nes/rtl/{module}.sv",b)
            print(f"\nset_global_assignment -name SYSTEMVERILOG_FILE {module}.sv",file=qsf)
    ports="""input wire [23:0] cart_addr,input wire [7:0] cart_in,
 input wire cart_rd,cart_wr,cart_stop,output wire [7:0] cart_out,output wire cart_hit,"""
    for name,at in (("nes_live_joint","output wire qmem_req"),
                    ("nes_native_capture201","output wire port_available"),
                    ("nes_native_frame201","output wire port_available")):
        replace(b/(name+".sv"),[(at,ports+at)])
    replace(b/"nes_live_joint.sv",[("nes_native_capture201 native_frame(",
          "nes_native_capture201 native_frame(.cart_addr(cart_addr),.cart_in(cart_in),.cart_rd(cart_rd),.cart_wr(cart_wr),.cart_stop(cart_stop),.cart_out(cart_out),.cart_hit(cart_hit),")])
    replace(b/"nes_native_compact181.sv",[
        ("output wire port_available","output wire [66:0] stream_bus,output wire port_available"),
        ("wire mixed_planes=", """assign stream_bus={accept && obj, same_object?rank_slot[rank]:object_count[6:0],
      rank,mask,key[37:0],copy_column,accept && obj && key[38],3'd0};
 wire mixed_planes=""")])
    replace(b/"nes_native_frame201.sv",[
        (" nes_native_compact181 compact(", """ wire [66:0] stream_bus;
 nes_port1207 cart(.clk(clk),.reset(reset),.stop(cart_stop),.start(capture_begin),
   .seal(owned),.valid_geometry(geometry_valid && !exception_count && palette_count==1),
   .generation(generation+16'd1),.groups(real_groups),.line(row_commit),.patched(row_patched),
   .changed(group_we),.y(committed_row),.col(column1187),.copying(cell_we),
   .x(stream_bus[9:4]),.cell_in({raw_cell[15:14],raw_cell[12:0]}),
   .sprite(stream_bus[66]),.spr_index(stream_bus[65:59]),.spr_data(stream_bus[58:10]),
   .count(object_count),.unsupported(stream_bus[3] || (cell_we && raw_cell[13])),
   .address(cart_addr),.read_n(cart_rd),.write_n(cart_wr),.din(cart_in),
   .dout(cart_out),.selected(cart_hit),.source_free(),.fault(),.retired());
 nes_native_compact181 compact(.stream_bus(stream_bus),""")])
    replace(b/"fxpak_nes_screen137_top.sv",[
      (" nes_live_joint core(", """ wire [7:0] cart_out;
 wire cart_hit,cart_stop;
 nes_domain_reset124 stream_reset(.clk(SNES_SYSCLK),.raw_reset(core_reset||!run_enable||sink_fault||native_spi_fault),.reset(cart_stop));
 nes_live_joint core(.cart_addr(SNES_ADDR_IN),.cart_in(SNES_DATA),.cart_rd(SNES_READ_IN),.cart_wr(SNES_WRITE_IN),
   .cart_stop(cart_stop),.cart_out(cart_out),.cart_hit(cart_hit),"""),
      (" assign consumer_oe=core_reset||(sink_oe204==bus_oe_n);", """ wire cart_access=cart_hit && !cart_stop && (SNES_READ_IN ^ SNES_WRITE_IN);
 assign consumer_oe=core_reset||(!cart_access && (sink_oe204==bus_oe_n));"""),
      ("assign consumer_dir=!consumer_oe&&(sink_oe204?bus_dir:sink_dir204);",
       "assign consumer_dir=!consumer_oe&&(cart_access?!SNES_READ_IN:(sink_oe204?bus_dir:sink_dir204));"),
      ("assign consumer_data=sink_oe204?bus_data:sink_data204;",
       "assign consumer_data=cart_access?cart_out:(sink_oe204?bus_data:sink_data204);")])


def compact(b):
    # Retire only the previous speculative 3A path. Unsupported 3A
    # transactions must fail closed. Keep the ordinary queue and verifier.
    with (b/"board.qsf").open("a") as qsf:
        for name in ("nes_rows1208","nes_queue_ram1208"):
            shutil.copy(ROOT/f"src/nes/rtl/{name}.sv",b)
            print(f"set_global_assignment -name SYSTEMVERILOG_FILE {name}.sv",file=qsf)
    replace(b/"nes_port1207.sv",[("nes_window1207 journal","nes_window1207 #(.ROW_BUFFER(1)) journal")])
    bridge=b/"nes_sink_bridge165.sv"
    text=bridge.read_text()
    old=text[text.index(" wire close1187"):text.index(" nes_sink_spi165 endpoint")]
    replace(bridge,[(old,""" wire close1187;
 assign accepting1186=1'b0;
 assign value1186=8'hff;
 nes_queue_ram1208 queue_ram(.reset(session_reset||stop||fault),.*);
""")])
    bus=b/"nes_sink_bus165.sv"
    text=bus.read_text()
    old=text[text.index(" wire window1186="):text.index(" wire verify_cmd=")]
    replace(bus,[(old,""),("||cart1186",""),
                 ("(cart1186&&tag==address&&(list1186||second_tag==address))||",""),
                 ("cart1186?(list1186?instruction:value1186):","")])


def share_objects(b):
    shutil.copy(ROOT/"src/nes/rtl/nes_obj1209.sv",b)
    with (b/"board.qsf").open("a") as qsf:
        print("set_global_assignment -name SYSTEMVERILOG_FILE nes_obj1209.sv",file=qsf)
    replace(b/"nes_native_compact181.sv",[
        ("output wire [66:0] stream_bus", """input wire [6:0] read_index,output wire [48:0] shared_data,
 output wire [66:0] stream_bus"""),
        (" reg [63:0] object_q;", """ reg [63:0] object_q;
 assign shared_data=object_q[48:0];"""),
        ("object_q<=objects[owned ? query_address[6:0]", "object_q<=objects[owned ? read_index")])
    replace(b/"nes_native_frame201.sv",[
        ("input wire clk,reset,release_frame,ppu_ce,rom_fault,", """input wire clk,reset,release_request,ppu_ce,rom_fault,
 output wire release_frame,"""),
        (" nes_port1207 cart(", """ wire [6:0] shared_index,read_index;
 wire [48:0] shared_data;
 wire shared_req,shared_grant,source_free,cart_fault;
 nes_obj1209 arbiter(.stop(cart_stop),.valid(geometry_valid && !rom_fault),
   .fault(cart_fault),.querying(accept_query && query_kind==2),.query_index(query_index[6:0]),.*);
 nes_port1207 #(.SHARED_OBJ(1)) cart(.shared_req(shared_req),.shared_grant(shared_grant),
   .shared_data(shared_data),.shared_index(shared_index),"""),
        (".source_free(),.fault(),.retired()",".source_free(source_free),.fault(cart_fault),.retired()"),
        (" compact(.stream_bus(", " compact(.read_index(read_index),.shared_data(shared_data),.stream_bus(")])
    # The export commit still establishes the display lease on its original
    # edge. Keep physical ownership until both clients have finished.
    replace(b/"nes_native_capture201.sv",[
        (" nes_native_frame201 #"," wire release_request;\n nes_native_frame201 #"),
        ("frame(.release_frame(effective_release)", "frame(.release_request(release_request),.release_frame(effective_release)"),
        (".release_frame(effective_release),.lease_valid", ".release_frame(release_request),.lease_valid")])


def pack_slots(b):
    shutil.copy(ROOT/"src/nes/rtl/nes_side1210.sv",b)
    with (b/"board.qsf").open("a") as qsf:
        print("set_global_assignment -name SYSTEMVERILOG_FILE nes_side1210.sv",file=qsf)
    replace(b/"nes_native_frame201.sv",[("nes_port1207 #(.SHARED_OBJ(1))",
         "nes_port1207 #(.SHARED_OBJ(1),.PACKED_SLOTS(1))")])


def build(out,rows=False,shared_obj=False,packed_slots=False):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="whole1207-") as tmp:
        b=Path(tmp)/"board"
        stage(b)
        if rows or shared_obj or packed_slots:
            compact(b)
        if shared_obj or packed_slots:
            share_objects(b)
        if packed_slots:
            pack_slots(b)
        shutil.copytree(b,out/"inputs")
        with (out/"compile.log").open("wb") as log:
            rc=subprocess.run([QUARTUS/"quartus_sh.exe","--flow","compile","board"],
                              cwd=b,stdout=log,stderr=subprocess.STDOUT).returncode
        if (b/"output_files").is_dir():
            shutil.copytree(b/"output_files",out/"output_files")
        return rc


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--rows",action="store_true")
    p.add_argument("--shared-obj",action="store_true")
    p.add_argument("--packed-slots",action="store_true")
    args=p.parse_args()
    raise SystemExit(build(args.out,args.rows,args.shared_obj,args.packed_slots))
