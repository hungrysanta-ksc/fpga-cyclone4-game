# SPDX-License-Identifier: MIT
"""Carry checked E1 display retirements to the NES-domain cold owner."""
from pathlib import Path
import sys
from build_nes_resident1245 import stage as previous, build, replace


def stage(b):
    previous(b)
    replace(b/"fxpak_nes_screen137_top.sv",[
        (" nes_live_joint core(",""" nes_live_joint core(.abandoned1246(abandon_hold),
  .receipt1246(tr_retired),.op1246(tr_op),.gen1246(tr_gen),""")])
    live=b/"nes_live_joint.sv"
    replace(live,[
        ("module nes_live_joint(","""module nes_live_joint(
 input wire abandoned1246,receipt1246,input wire [7:0] op1246,input wire [15:0] gen1246,"""),
        ("wire native_spi_reset,scratch_fault1191;", "wire scratch_fault1191;"),
        ("wire tile_abort,tile_ack,tile_covered;","""wire native_spi_reset;
 wire tile_abort,tile_ack,tile_covered;
 wire cold1246,commit1246,overflow1246;
 wire [15:0] owner1246;
 nes_cold1246 retire_cold(.host_reset(native_spi_reset),.host_clk(host_clk),.clk(clk),.reset(reset),.stop(cart_stop),
   .abandon_hold(abandoned1246),.retired(receipt1246),.op(op1246),.generation(gen1246),
   .permitted(retire_permitted204),.cold(cold1246),.commit(commit1246),
   .owner(owner1246),.overflow(overflow1246));"""),
        (".reader_drained(reader_drained204 && (!input_detached1190||old_display1192)),.retire_commit(retire_commit204),.retire_generation(retire_gen204)",
         """.reader_drained(reader_drained204 && (cold1246||!input_detached1190||old_display1192)),
 .retire_commit(cold1246 ? commit1246 : retire_commit204),
 .retire_generation(cold1246 ? owner1246 : retire_gen204)"""),
        ("direct_path(.tile_abort(tile_abort)", "direct_path(.tile_abort(tile_abort || cold1246)"),
        ("native_export(.warm_map(warm_map)", "native_export(.warm_map(warm_map && !cold1246)"),
        (".reset(reset),.start_permitted(export_permitted204", ".reset(reset||cart_stop),.start_permitted(export_permitted204"),
        ("assign out_native_spi_fault=native_spi_fault||", "assign out_native_spi_fault=overflow1246||native_spi_fault||")])
    with (b/"board.sdc").open("ab") as sdc:
        sdc.write(b"\n"+Path("tests/nes-functional/cold1246.sdc").read_bytes())
    with live.open("ab") as out:
        out.write(b"\n"+Path("tests/nes-functional/nes_cold1246.sv").read_bytes())


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
