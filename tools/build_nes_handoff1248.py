# SPDX-License-Identifier: MIT
"""Connect checked E1 map proof to both physical banks and wait for 65816 fetch."""
from pathlib import Path
import sys
from build_nes_runtime1246 import stage as previous, build, replace
from bridge_nes_resume1247 import contents, cart, install
from test_nes_resume1247 import journal

TB=Path("tests/nes-functional")
PORT="""input wire cold_commit,proof_valid,input wire [7:0] proof_byte,
 input wire [11:0] proof_offset,output wire proof_take,input wire [15:0] cold_owner,
 input wire rebuilding,output wire joined,seeded,proof_bad,"""
WIRE="""output wire proof_send,output wire [19:0] proof_word,input wire joined,"""

def stage(b):
    previous(b)
    journal(b,b)
    # The same gate is used by the stand-alone readback bench.
    replace(b/"nes_window1207.sv",[
        ("input wire cold_commit,proof_valid", "input wire rebuilding,cold_commit,proof_valid"),
        ("nes_resume1247 resume(.failed", "nes_resume1247 resume(.cold(rebuilding && cold),.failed")])
    with (b/"nes_window1207.sv").open("ab") as f:
        f.write(b"\n"+(TB/"nes_resume1247.sv").read_bytes())
    # A full map is a sequence of non-overlapping section-2 E1 packets.
    # Use the actual packet offsets, not the destination's read counter.
    replace(b/"nes_sink_spi165.sv",[
        ("module nes_sink_spi165(", "module nes_sink_spi165("+WIRE),
        (" wire map_end=", """ reg map_write;
 always @(posedge clk)begin
   if(reset || ss[1])map_write<=0;
   else if(byte_step && command==8'he1)case(byte_count)
    1:map_write<=incoming==2;
    2:map_write<=map_write && incoming==2;
    12:map_write<=map_write && incoming<16;
    default:;
   endcase
 end
 assign proof_send=map_write && byte_step && can_write && !stop && !fault &&
      byte_count>=17 && byte_count<=expected_length;
 assign proof_word={ordinal1186[11:0]+({3'b0,byte_count}-12'd17),incoming};
 // Only an idle, fully validated SEAL receipt can signal switchover.
 (* async_reg="true" *) reg [1:0] entered;
 always @(posedge clk)
  if(reset || abandon_hold)entered<=0;
  else entered<={entered[0],joined};
 wire map_end="""),
        ("(progress&&idle_receipt)", "((returned_op==3 ? entered[1] : progress)&&idle_receipt)")])
    ports=".proof_send(proof_send),.proof_word(proof_word),.joined(joined),"
    replace(b/"nes_sink_bridge165.sv",[
        ("module nes_sink_bridge165(","module nes_sink_bridge165("+WIRE),
        ("nes_sink_spi165 endpoint(","nes_sink_spi165 endpoint("+ports)])
    replace(b/"fxpak_nes_screen137_top.sv",[
        ("wire cart_hit,cart_stop,abandon_hold;","wire proof_send,joined;wire [19:0] proof_word;\n wire cart_hit,cart_stop,abandon_hold;"),
        ("nes_live_joint core(","nes_live_joint core("+ports),
        ("nes_sink_bridge165 sink(","nes_sink_bridge165 sink("+ports)])
    replace(b/"nes_live_joint.sv",[
        ("module nes_live_joint(","module nes_live_joint(input wire proof_send,input wire [19:0] proof_word,output wire joined,"),
        (" nes_native_capture201 native_frame(", """ wire proof_valid,proof_take,proof_ready,proof_bad;
 wire [19:0] held_proof;
 nes_native_mailbox165 #(.WIDTH(20)) compare_cdc(
  .src_clk(host_clk),.dst_clk(clk),.reset(reset||cart_stop),
  .src_valid(proof_send),.src_ready(proof_ready),.src_data(proof_word),
  .dst_valid(proof_valid),.dst_ready(!cold1246 || proof_take),.dst_data(held_proof));
 nes_native_capture201 native_frame(.seeded(),.cold_commit(commit1246),.cold_owner(owner1246),
  .proof_valid(proof_valid),.proof_take(proof_take),.proof_offset(held_proof[19:8]),
  .proof_byte(held_proof[7:0]),.proof_bad(proof_bad),.joined(joined),.rebuilding(cold1246),"""),
        ("nes_cold1246 retire_cold(", "nes_cold1246 retire_cold(.joined(joined),.overrun(proof_send && !proof_ready),"),
        ("module nes_cold1246(","module nes_cold1246(input wire joined,overrun,"),
        ("if(abandoned[1])cold<=1;","if(abandoned[1])cold<=1;else if(joined)cold<=0;"),
        ("send && !accept)overflow", "((send && !accept)||overrun))overflow"),
        ("storage_fault[0],scratch_fault1191","storage_fault[0],scratch_fault1191||proof_bad")])
    # Serialise the two full bank seeds. Keep the collector idle over the
    # migration. Reset its generation at the same STOP as the two journals.
    replace(b/"nes_native_capture201.sv",[
        ("module nes_native_capture201(","module nes_native_capture201("+PORT),
        (".release_request(release_request),.release_frame(effective_release)", """.reset(reset||cart_stop),
     .release_request(release_request || (rebuilding && (waiting_display || seeded))),
     .release_frame(effective_release)""")])
    replace(b/"nes_native_frame201.sv",[
        (" cart(.tile_covered", """ cart(.rebuilding(rebuilding),.joined(joined),.seeded(seeded),.proof_bad(proof_bad),
    .proof_valid(proof_valid),.proof_take(proof_take),.proof_offset(proof_offset),.proof_byte(proof_byte),
    .cold_commit(cold_commit),.cold_owner(cold_owner),.tile_covered"""),
        ("input wire tile_covered", PORT+"input wire tile_covered")])
    replace(b/"nes_port1207.sv",[
        ("input wire tile_covered",PORT+"input wire tile_covered"),
        (" journal(.source_free", " journal(.permit(permit),.bad(proof_bad),.source_free"),
        (" nes_window1207 #", """ wire permit;
 reg armed,entered_direct;
 // The first read authorizes migration. A later read validates the
 // same permission. Wait for the direct entry fetch before releasing ARM.
 always @(posedge clk)
   if(reset || stop)begin armed<=0;entered_direct<=0;end
   else if(!read_n && write_n && rebuilding && permit)begin
     if(address==24'h41040d)armed<=1;
     if(armed && address==24'h00a000)entered_direct<=1;
   end
 assign seeded=permit;
 assign joined=entered_direct;
 nes_window1207 #"""),
        ("assign dout=oam_status", "assign dout=address==24'h41040d ? (permit && rebuilding ? 8'ha7:8'h00) : oam_status")])
    rom=install(cart(contents(b)))
    raw=rom[:0x13c0]+rom[0x7fc0:]+rom[0x1400:0x1c00]+rom[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes(("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024))).encode())
    assert cart(contents(b))==rom
    constraints=(TB/"cold1246.sdc").read_text().split("set z [cdc181_exact [format {%s|abandoned")[0]
    constraints=constraints.replace("$c1246|nes_native_mailbox165:receipt",
        "nes_live_joint:core|nes_native_mailbox165:compare_cdc").replace("n<16","n<20")
    with (b/"board.sdc").open("ab") as f:
        f.write(("\n"+constraints+"""
set a [get_registers {*|nes_port1207:cart|entered_direct}]
set z [get_registers {*|nes_sink_spi165:endpoint|entered[0]}]
if {![get_collection_size $a] || ![get_collection_size $z]} {error "missing handoff synchronizer"}
set_max_delay 11.904 -from $a -to $z
set_false_path -hold -from $a -to $z
""").encode())

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
