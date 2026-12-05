"""Compare READY admission with 1076, then stream the entire 1.25 MiB image size."""
import subprocess
import tempfile
from pathlib import Path

from check_ff3_checkpoint_rtl import BIN
from prepare_voyage1073 import ROOT
from prepare_voyage1077 import BASE, OUT


def run():
    with tempfile.TemporaryDirectory(prefix="voyage-admit-") as temp:
        work=Path(temp)
        def call(name, *args):
            result=subprocess.run([BIN/(name+".exe"),*args], cwd=work, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT,timeout=600)
            if result.returncode or b"** Fatal" in result.stdout or b"** Error" in result.stdout:
                raise RuntimeError(result.stdout[-1200:].decode(errors="replace"))
            return result.stdout

        call("vlib","work")
        name="nes_rom_loader.sv"
        old=(BASE/"board"/name).read_text().replace("module nes_rom_loader #","module prior_loader #")
        (work/"prior.sv").write_text(old)
        bench="""module admission;
 reg clk=0,reset=0,go,last,start,stop,valid,blocked;
 reg [15:0] phases;
 reg failed,full;
 nes_rom_loader dut(.mem_clk(clk),.reset(reset),.load_begin(go),.load_end(last),.start(start),
   .stop(stop),.load_valid(valid),.commands_blocked(blocked));
 prior_loader ref0(.mem_clk(clk),.reset(reset),.load_begin(go),.load_end(last),.start(start),
   .stop(stop),.load_valid(valid),.commands_blocked(blocked));
 initial begin
   force dut.phase=phases; force ref0.phase=phases;
   force dut.fault=failed; force ref0.fault=failed;
   force dut.count_complete=full; force ref0.count_complete=full;
   for(integer state_no=0;state_no<16;state_no++)
     for(integer ctl=0;ctl<256;ctl++)begin
       phases=16'h1<<state_no;
       {go,last,start,stop,valid,blocked,failed,full}=ctl;
       #1;if(dut.to_ready!==ref0.to_ready || $isunknown(dut.to_ready)) $fatal;
     end
   $display("PASS 4096 READY transitions");$finish;
 end
endmodule"""
        pins=(ROOT/"tests/nes-functional/ff3_load_count_tb.sv").read_text().replace("[19:0] count","[20:0] count").replace("#150ms","#250ms")
        (work/"bench.sv").write_text(bench+"\n"+pins)
        call("vlog","-sv","prior.sv",OUT/"board"/name,"bench.sv")
        for label,args in [("admission",["admission"]),("load",["-gBYTES=1310720","-gPRG_BYTES=1048576","ff3_load_count_tb"])]:
            log=call("vsim","-c",*args,"-do","onerror {quit -code 1}; run -all; quit -f")
            assert b"PASS" in log
            (OUT/("loader-"+label+".log")).write_bytes(log)

if __name__=="__main__":
    run()
