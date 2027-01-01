# SPDX-License-Identifier: MIT
"""Find the newly exposed right edge in a frozen 33-cell BG group."""
from board_fps1474 import inherited as old,OUT as BASE
from prepare_boards1311 import edit
from shutil import copytree
OUT=BASE.parent/'nes-window1475'


def inherited(k):
    return BASE/'v47/fit/inputs' if k=='v47' else old(k)


def prepare():
    root=OUT/'active/v47'
    copytree(inherited('v47'),root)
    edit(root/'nes_native_frame201.sv',
         ('wire [4:0] walk;', 'wire [4:0] walk;wire [5:0] exposed;'),
         ('.walk(walk),','.walk(walk),.exposed(exposed),',2))
    edit(root/'nes_native_raster181.sv',
         ('input wire [4:0] walk,','input wire [4:0] walk,input wire [5:0] exposed,'),
         ("10'd0,walk,", "4'd0,exposed,walk,"))
    edit(root/'nes_native_compact181.sv',
         ('output wire [4:0] walk,','output wire [4:0] walk,output wire [5:0] exposed,'),
         ('wire changed;', '''wire changed;
 // During the spare clocks after BG cell 32, look up its complete
 // physical tag and palette in the frozen row. 0..31 are map indices,
 // 32 means unresolved. Do not change a committed group's column 33.
 reg [15:0] tail;
 reg [5:0] seek,found,locked;
 reg shifted;
 wire [5:0] source33=shift==1 ? found : 6'd1;
 wire clash=shift!=0 && (source33[5] || (shifted && locked!=source33));
 assign exposed=walk==1 ? {1'b1,found[4:0]} : 6'd0;'''),
         ("|| different || !previous_valid || row_fine==0 || row_fine!=last_fine+3'd1;",
          """|| different || !previous_valid || clash ||
   (shifted && exception_count!=exception_base) ||
   ((row_fine==0 || row_fine!=last_fine+3'd1) &&
    (shift!=0 || shifted || special || exception_count!=exception_base));"""),
         ('copy_busy ? next_column : reference_x','copy_busy ? next_column : column==33 ? seek : reference_x'),
         ('if(prefetch)current_x<=x_coarse;', '''if(prefetch)current_x<=x_coarse;
     if(write_cell && column==32)begin
       tail<=cell_value;seek<=0;found<=32;
     end else if(column==33 && seek!=33)seek<=seek+1'b1;
     // map_q is synchronous. Never compare the stale pre-search word.
     if(column==33 && seek!=0 && seek!=33 && found[5] && map_q==tail)found<=seek-1'b1;
     if(commit_row && !row_patched && !empty_row)begin
       if(changed)shifted<=0;
       else if(shift!=0)begin shifted<=1;locked<=source33;end
     end'''),
         ('bank<=0;start_x<=0;', 'bank<=0;shifted<=0;locked<=0;seek<=0;found<=32;start_x<=0;'),
         ('!(column==32 && shift!=0 && scroll_pixel==0)', '!(column==32 && (shift==1 || (shift!=0 && scroll_pixel==0)))'))


if __name__=='__main__':prepare()
