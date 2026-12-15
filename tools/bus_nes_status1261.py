# SPDX-License-Identifier: MIT
"""Run the actual sink and SPI with simultaneous status reads on the first E1."""
from pathlib import Path
import sys
import bus_nes_handoff1248 as bus
from bus_nes_rejoin1249 import join,POLLS,T
from chain_nes_epoch1250 import replace

prepare=bus.prepare

def checks(tb,board):
    prepare(tb,board)
    s=tb.read_text()
    s=replace(s," integer stream,", """ integer pad_writes=0,hints=0;
 always @(negedge clk)if(dut.pad_commit)pad_writes++;
 integer stream,""")
    # A control read is exactly 16 host clocks. Insert it into the
    # existing low half cycle, with no change to SPI byte timing.
    s=replace(s,"mosi=tx[a][h]; wait_c(16);","""mosi=tx[a][h];
     if(a==1 && h==7 && tx[0]=='he1)begin
       fetch('h6003,'h80); hints++;
     end else wait_c(16);""")
    s=replace(s,"  // Put an unretired BEGIN","""  fetch('h6003,0);
  put('h6002,'hcd);put('h6003,'hab);
  fetch('h6003,0);
  if(dut.pad_buttons!==16'habcd || pad_writes!=1)$fatal(1,"pad write");
  // Put an unretired BEGIN""")
    s=replace(s,"fetch('h6000,1);put('h606b,1);","""fetch('h6000,1);fetch('h6003,1);
  stop=1;fetch('h6003,'h40);stop=0;fetch('h6003,1);
  put('h606b,1);fetch('h6003,'h40);""")
    s=replace(s,"  fetch('h6001,0);","  fetch('h6001,0);fetch('h6003,0);")
    s=replace(s,"fetch('h6000,1);fetch('h6004","fetch('h6003,1);fetch('h6000,1);fetch('h6004")
    s=replace(s,'  $display("PASS1244',"""  fetch('h6003,'h40);
  if(pad_writes!=1 || hints!=197)$fatal(1,"status count");
  $display("PASS1261 hints=%0d pad=%0d stop_ready=1 bad_crc=1",hints,pad_writes);
  $display("PASS1244""")
    tb.write_text(s)

if __name__=="__main__":
    dest,questa,board,arm=map(Path,sys.argv[1:])
    bus.prepare=checks
    bus.test(dest,questa,board,arm,T/"gate06",build=join,packets=195,extra=15+POLLS)
    for f in ("feedback.txt","wire.txt"):
        p=dest/f if f=="feedback.txt" else arm/f
        assert p.read_bytes()==(arm.parent.parent/"nes-window1252/bus01"/f).read_bytes()
    assert "PASS1261 " in (dest/"vsim.log").read_text(errors="replace")
