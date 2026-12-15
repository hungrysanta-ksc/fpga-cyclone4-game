# SPDX-License-Identifier: MIT
"""Real cold capture under serial input pressure; stop at the first full proof."""
from pathlib import Path
import shutil,sys
import test_nes_epoch1250 as epoch
from test_nes_epoch1250 import P,TB,game,split,once
from profile_nes_overlap1251 import ROOT

def inputs(wd,b):
    epoch.inputs(wd,b)
    shutil.copy(ROOT/"arm01/host.txt",wd)
    spi=(TB/"host1214.svh").read_text().split(" initial begin")[0]
    # 84 MHz / 32 = 2.625 MHz. Round half periods up, in ps.
    spi=spi.replace("#42.955;","#200000;").replace("#41.236;","#190477;").replace("#429.546;","#2000000;")
    spi+=(TB/"pressure1251.svh").read_text()
    p=wd/"sram1211_input.svh"
    s=once(p.read_text()," nes_native_queue1191 fifo1211",spi+"\n nes_native_queue1191 fifo1211")
    s=once(s,".host_ready(1'b1),","")
    p.write_text(once(s,"if(host_valid)","if(host_valid && host_ready)"))

def bench(b):
    s=epoch.bench(b)
    for a,t in [("if(host_valid)$fdisplay","if(host_valid && host_ready)$fdisplay"),
                (".ack_valid(popped==pushed)",".ack_valid(ack_in)"),
                (".ack_accept(1'b1),.ack_generation(query_generation)",".ack_accept(source_yes),.ack_generation(source_g)"),
                ("page50<4","page50<1"),
                ("while(popped!=pushed || exporter.state!=0)step();","while(popped!=pushed || exporter.state!=0 || !done51)step();"),
                ("if(started50!=4 || taken50!=16384","if(started50!=1 || taken50!=4096"),
                (' $display("PASS1250','   $display("PRESSURE1251 %d %d %d %d %d",done51-base,peak_records,tries51,clashes1211,bytes14);\n $display("PASS1250')]:
        s=once(s,a,t)
    return s

if __name__=="__main__":
    split.align=True
    game.bootstrap=split.shifted
    game.SV+=["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
              "nes_sram1211.sv","nes_native_capture201.sv","nes_capture_lease201.sv",
              "nes_native_spi165.sv","nes_input_times1035.sv"]
    game.bench=bench
    game.physical=inputs
    if not (ROOT/"state02").exists():shutil.copytree(epoch.W/"state02",ROOT/"state02")
    game.run(*map(Path,sys.argv[1:5]))
