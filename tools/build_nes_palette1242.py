# SPDX-License-Identifier: MIT
"""Reuse the existing two palette banks as the reference for each line."""
import sys
from pathlib import Path
from build_nes_oam1242 import stage as previous, build, replace


def stage(board):
    previous(board)
    palette(board)


def palette(board):
    replace(board/"nes_native_raster181.sv",[
        ("reg [191:0] held_palette,line_palette;", """reg [191:0] line_palette;
 reg [5:0] backdrop,scan_color;
 reg comparing,scan_q,different;"""),
        ("=held_palette[6*pc+pb]", "=line_palette[6*pc+pb]"),
        ("line_palette!=held_palette", "different"),
        ("color_q<=colors[{query_bank[0],query_color}]", "color_q<=colors[comparing ? {copy_bank,copy_offset} : {query_bank[0],query_color}]"),
        ("{48'd0,color_q}", "{50'd0,color_q[5:4],color_q[6]?4'd0:color_q[3:0]}"),
        ("held_palette<=0;", "comparing<=0;scan_q<=0;different<=0;backdrop<=0;"),
        ("   if(copy_busy)begin", """   // Use the immutable line snapshot. The synchronous read returns
   // one clock later. Patched lines never replace the reference bank.
   scan_q<=comparing;
   scan_color<=copy_color;
   if(scan_q && scan_color!=color_q[5:0])different<=1;
   if(comparing)begin
    copy_offset<=copy_offset+1'b1;
    if(&copy_offset)comparing<=0;
   end
   if(copy_busy)begin"""),
        ("{2'b0,copy_color[5:4],copy_gray?4'd0:copy_color[3:0]}", "{1'b0,copy_gray,copy_color}"),
        ("   if(line_start)begin", """   if(line_start)begin
    if(copy_busy || comparing || scan_q)errors[1]<=1;
    comparing<=palette_count!=0;copy_offset<=0;different<=0;"""),
        ("held_palette[5:0]", "backdrop"),
        ("   if(active && row_commit)begin", """   if(active && row_commit)begin
    if(comparing || scan_q || line_start)errors[1]<=1;"""),
        ("held_palette<=line_palette;", "backdrop<=line_palette[5:0];")])


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
