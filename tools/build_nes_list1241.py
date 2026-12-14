# SPDX-License-Identifier: MIT
"""Use a separate consumer-key store and the producer's immutable plan."""
from pathlib import Path
import sys
from build_nes_rows1238 import stage as previous, build
from build_nes_issue1229 import replace


def stage(b):
    previous(b)
    src=Path(__file__).resolve().parents[1]/"src/nes/rtl"
    replace(b/"nes_native_raster181.sv",[
        ("output wire [5:0] column1187,", "output wire [2:0] fine1241,output wire [5:0] column1187,"),
        ("assign column1187=", "assign fine1241=line_fine;\n assign column1187=")])
    replace(b/"nes_native_frame201.sv",[
        ("wire [5:0] real_groups;", "wire [2:0] fine1241;wire [5:0] real_groups;"),
        (".col(column1187)", ".line_fine(fine1241),.col(column1187)"),
        ("raster(.column1187", "raster(.fine1241(fine1241),.column1187")])
    replace(b/"nes_port1207.sv",[
        ("input wire line,patched", "input wire [2:0] line_fine,input wire line,patched"),
        (" // One shared write port.", (src/"nes_list1241.svh").read_text()+"\n // One shared write port."),
        ("{1'b0,ref_idx}:address[9:2]", "{1'b0,ref_idx}:list_hit ? {3'b000,list_index}:address[9:2]"),
        ("assign ref_wait=side_select", "assign ref_wait=(side_select || list_hit)"),
        ("primary||side_select;", "primary||side_select||list_hit;"),
        ("assign dout=health?", "assign dout=list_hit ? list_byte : health?")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
