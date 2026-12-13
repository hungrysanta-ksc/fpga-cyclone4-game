# SPDX-License-Identifier: MIT
"""Replay the 1218 service pins. Read every frozen side word by index."""
from pathlib import Path
import sys
import test_nes_service1218 as test
from test_nes_direct1215 import simulate, replace, P

OBSERVE="""
 wire ref_wait,ref_live;
 wire [31:0] ref_word;
 wire [15:0] ref_gen;
 reg [7:0] seen19;
 wire [6:0] ref_idx=seen19[6:0];
 wire ref_req=ref_live && !seen19[7];
 reg pending19;
 always @(posedge clk)begin
   if(reset || capture_begin)begin seen19<=0;pending19<=0;end
   else begin
     pending19<=ref_req && !ref_wait;
     if(ref_req && !ref_wait)seen19<=seen19+1'b1;
     if(pending19)begin
       if(ref_gen!==generation || ref_word!==expect1210[seen19-1])$fatal(1,"side address");
       $display("WORD1219 %0d %0d %08x",f,seen19-1,ref_word);
     end
   end
 end
"""


def connect(wd,sources):
    test.connect(wd,sources)
    replace(wd/"window1207_guard_tb.sv",[(" reg clk=0"," wire [15:0] ref_gen;\n reg clk=0")])
    replace(wd/"driver.sv",[
        (" nes_native_frame201 #", OBSERVE.split(" always @")[0]+" nes_native_frame201 #"),
        ('include "side1210_check.svh"','include "side1210_check.svh"\n always @'+OBSERVE.split(" always @")[1]),
        ('     $display("capture1207', '     if(seen19!==plans1210)$fatal(1,"missed descriptor");\n     $display("capture1207')])


if __name__=="__main__":
    out,questa,test.prev.pace.pins.board=map(Path,sys.argv[1:])
    test.CPU=P/"nes-window1218/cpu03"
    test.prev.pace.pins.cache=test.ROOT/"receiver.txt"
    simulate(out,questa,test.prev.pace.pins.board,False,connect)
