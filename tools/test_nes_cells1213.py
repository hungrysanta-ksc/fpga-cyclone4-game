# SPDX-License-Identifier: MIT
"""Differential comparison with the original 1212 codec and SPI endpoint."""
from pathlib import Path
import sys
from test_nes_compact1213 import OLD,replace
from test_nes_borrow1212 import check


def wire(wd,literal=False):
    codec=(OLD/"nes_geometry_sender653.sv").read_text()
    # For the second wire format use the 1212 datapath with just its
    # raw fallback disabled. Also dump each D1 for independent decoding.
    if literal:
        assert "wire fallback=index==cells && !matched;" in codec
        codec=codec.replace("wire fallback=index==cells && !matched;","wire fallback=1'b0;")
    spi=(OLD/"nes_native_spi165.sv").read_text()
    (wd/"old.sv").write_text((codec+"\n"+spi).replace("nes_geometry_sender653","baseline_codec")
                             .replace("nes_native_spi165","nes_spi1211_reference"))
    cases=(Path(__file__).resolve().parents[1]/"tests/nes-functional/cells1213.svh").read_text()
    replace(wd/"borrow1212_tb.sv",[
        ("compare_word,ready_old,expected[popped]","host_valid,ready_old,expected[popped]"),
        ("(!damage && host_data!==expected[popped])",
         """(!damage && (expected[popped][95:93]==0 ?
             {host_data[95:93],host_data[16:0]}!=={3'd0,expected[popped][63],expected[popped][15:0]} :
             host_data!==expected[popped]))"""),
        ("src_valid=1;src_data=v;", "src_valid=1;src_data=v[95:93]==0 ? {7'd0,v[63],v[15:0],72'd0}:v;"),
        ("reg [95:0] expected[0:255]","reg [95:0] expected[0:2047]"),
        ("integer i;\n initial begin","integer i;\n"+cases+"\n initial begin"),
        ("   restart();\n   // Cancel","   extra_frames();\n   restart();\n   // Cancel"),
        ("   wait(spi.available && old.available);","   wait(spi.available && old.available);\n    check_block();"),
        ("   $display(\"PASS1212 SPI", """   if(!raw_blocks || !packed_blocks || worst>0)$fatal(1,"codec paths");
   $display("PASS1213 modes %0d %0d delta %0d %0d",raw_blocks,packed_blocks,best,worst);
   $display("PASS1213 SPI"""),
        ("#3000000;","#30000000;")
    ])


    if literal:
        replace(wd/"borrow1212_tb.sv",[
            ("if(!raw_blocks || !packed_blocks || worst>0)","if(raw_blocks || !packed_blocks || worst>0)"),
            ("tx[0]=8'hd1;transfer(n+3);","""tx[0]=8'hd1;transfer(n+3);
    if(spi.cells!=0)begin
      $write("DUMP1213 %0d %0d ",spi.cell_base,spi.cells);
      for(j=1;j<=n;j++)$write("%02x",rx[j]);
      $display("");
    end""")
        ])


if __name__=="__main__":
    check(*map(Path,sys.argv[1:4]),augment=lambda wd:wire(wd,sys.argv[4:]==["literal"]))
