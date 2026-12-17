# SPDX-License-Identifier: MIT
"""Shared pins, both Mesen bus traces, and independent cartridge responses."""
import re
import shutil
import sys
from pathlib import Path
import test_nes_service1217 as prev
from test_nes_direct1215 import simulate,replace,TB
from replay_nes_service1218 import BASE,ROOT,SLOT,rows

DUAL="""
 wire [1:0] sel18,mo18,f18;
 wire [31:0] done18[0:1];
 for(genvar k18=0;k18<2;k18++)begin:receivers
   service1218 #(.LEAD(k18==0?6:24)) cpu(clk,dst_clk,reset,ss14,sck14,mosi14,
      ticks,sel18[k18],mo18[k18],f18[k18],done18[k18]);
 end
 wire selected17=&sel18,fault17=|f18,miso17=mo18[0];
 always @(posedge dst_clk)if(!reset && (fault17 || (|sel18 && s_spi) ||
                    (|sel18 && (sel18!=3 || mo18[0]!==mo18[1]))))$fatal(1,"dual sink");
"""


def connect(wd,sources):
    prev.ROOT=ROOT
    prev.connect(wd,sources)
    for name in ("nes_sink_bus165.sv","sink-program.hex"):
        shutil.copy(prev.pace.pins.board/name,wd)
    shutil.copy(TB/"service1218.sv",wd)
    sources.extend(["nes_sink_bus165.sv","service1218.sv"])
    log=(BASE/"cap01/capture.log").read_text()
    origin=int(re.search(r"BEGIN1214 907 (\d+)",log)[1])+305881
    for lead in (6,24):
        cpu=CPU/f"s1-p{lead}-c1"
        epoch=rows(cpu/"events")[0][2]
        with (wd/f"cpu{lead}.txt").open("w") as out:
            for g,t,op,a,v in rows(cpu/"queue.log"):
                print(g,t-epoch+origin,op,a,v,file=out)
    side=wd/"service1217.svh"
    text=side.read_text()
    replace(side,[(text[:text.index(" integer side_fd")],""),
        # Align the end of the E1 strobe to the source-clock lattice.
        # Adjust CS hold by less than one clock. Charge the full setup.
        ("#42.955;ss14=1;#429.546;", """if(!side_step)begin
       if(start_at*10.0+30812.0-$realtime<37.0 ||
          start_at*10.0+30812.0-$realtime>50.0)$fatal(1,"CS hold");
       #(start_at*10.0+30812.0-$realtime);
     end else #42.955;
     ss14=1;#429.546;"""),
        (text[text.index(" wire selected17"):text.index(" task automatic side_io")],DUAL),
        (text[text.index("     if(!side_step)begin"):text.index("     if(ticks-start_at")],
         '     if(side_step && (done18[0]!=g14-906 || done18[1]!=g14-906))$fatal(1,"no retirement");\n')])
    replace(wd/"host1214.svh",[
        ("side_step<2",f"side_step<={SLOT}"),
        ("             side_io();",f"             if(side_step==0 || side_step=={SLOT})side_io();"),
        ("side_step!=2",f"side_step!={SLOT+1}")])


if __name__=="__main__":
    out,questa,prev.pace.pins.board,CPU=map(Path,sys.argv[1:])
    prev.pace.pins.cache=ROOT/"receiver.txt"
    simulate(out,questa,prev.pace.pins.board,False,connect)
