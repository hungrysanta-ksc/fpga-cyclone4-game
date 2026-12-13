# SPDX-License-Identifier: MIT
import argparse
from pathlib import Path
import tempfile
import shutil
from measure_nes_aperture1164 import ROOT,run_process


def run(board,out,pages,binpath):
    tb=ROOT/"tests/nes-functional"
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="cartbus1186-") as folder:
        wd=Path(folder)
        names=["nes_sink_bridge165","nes_sink_spi165","nes_sink_bus165","nes_domain_reset124",
               "nes_e0_image1184","nes_map_bus1184","nes_cart_delta1186","nes_capture_delta1185"]
        for n in [*(n+".sv" for n in names),"sink-program.hex","list1186.hex"]:
            shutil.copy(board/n,wd/n)
        s=(tb/"progress680_tb.sv").read_text().split(" initial begin")[0]
        s=s.replace(" nes_sink_bridge165 dut(", """ reg [31:0] sampled;
 always @(posedge clk)sampled<={address,din};
 nes_sink_bridge165 dut(.sampled_bus(sampled),.menu_status(8'd0),""")
        (wd/"cart_tb.sv").write_text(s+(tb/"cart1186_body.svh").read_text())
        (wd/"pages.hex").write_text(pages.read_bytes().hex("\n"))
        def cmd(tool,args,name):
            return run_process(binpath/(tool+".exe"),args,wd,out/(name+".log"))
        cmd("vlib",["work"],"library")
        cmd("vlog",["-sv","C:/altera_lite/25.1std/quartus/eda/sim_lib/altera_mf.v",
                    *(n+".sv" for n in names),"cart_tb.sv"],"build")
        shutil.copy(tb/"cart1186_pages_tb.sv",wd)
        cmd("vlog",["-sv","cart1186_pages_tb.sv"],"pages_build")
        result=cmd("vsim",["-c","cart1186_pages_tb","-do",
                          "onerror {quit -code 1};run -all;quit -f"],"pages")
        assert "PASS1186 all 71" in result
        shutil.copy(wd/"actual.txt",out/"journal.txt")
        for ph in ("0","3.5"):
            result=cmd("vsim",["-c","progress680_tb","-gPHASE="+ph,"-do",
                               "onerror {quit -code 1};run -all;quit -f"],"phase"+ph)
            assert "PASS1186" in result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ["board","out","pages","binpath"]:p.add_argument(name,type=Path)
    a=p.parse_args();run(*(v.resolve() for v in vars(a).values()))
