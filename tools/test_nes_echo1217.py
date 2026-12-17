# SPDX-License-Identifier: MIT
"""Corrupt each echo after all accepted bytes, including a later correct rewrite."""
from pathlib import Path
import sys
from test_nes_sram1211 import simulate
from test_nes_direct1215 import replace


def inject(wd,sources):
    replace(wd/"window1207_bus.svh",[
        ("task automatic cycle;", "bit injecting=0;\ntask automatic cycle;"),
        ("   receipt(g-904,g[0]);","   if(!injecting)receipt(g-904,g[0]);")])
    replace(wd/"window1207_guard_tb.sv",[
        (" integer i;\n reg [7:0] r;", " integer i,l;\n reg [7:0] r;"),
        ("#5000000;", "#18000000;"),
        ('   $display("PASS1207 guards");',"""   cancel();injecting=1;
   for(l=0;l<5;l++)begin
     begin_page(2);consume_all(906);
     if(!dut.receipt || !active || fault)$fatal(1,"receipt");
     if(l<4)begin
       send('h6070+l,8'hff);
       if(!fault)$fatal(1,"bad lane %d",l);
       receipt(2,0);
     end else begin
       send('h6070,2);send('h6071,0);send('h6072,0);
       repeat(4)cycle();send('h6062,1);
     end
     if(!fault || !active || retired)$fatal(1,"accepted wrong echo");
     cancel();
   end
   injecting=0;
   begin_page(2);consume_all(906);finished=0;
   begin_page(1);consume_all(905);finished=0;
   if(!active || busy || fault || dut.check_map.usable!=3)$fatal(1,"reseed echo");
   $display("PASS1217 bad echo 4 missing 1 reseed 2");
   $display("PASS1207 guards");""")])


if __name__=="__main__":
    out,q,b=map(Path,sys.argv[1:])
    simulate(out,q,b,True,inject)
    assert "PASS1217 bad echo" in (out/"guards.log").read_text()
