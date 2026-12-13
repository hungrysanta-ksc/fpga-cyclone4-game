# SPDX-License-Identifier: MIT
"""Replay the same ordered row and PRG/DMC streams as the 1221 tail test."""
from pathlib import Path
import sys
import test_nes_ppu1221 as base

original=base.bench
EARLY=True


def bench(tail=True):
    code=original(tail)
    point="   if(dut.td)begin"
    assert code.count(point)==1
    code=code.replace(point,'''   if(playing && dut.source.reserve)
     $display("HOLE %0d %0d %0d %h",g,tick,dut.cursor,dut.source.tile_address);
   if(playing && dut.patch)
     $display("PATCH %0d %0d %0d %0d",g,tick,dut.dest,dut.cursor);
   if(playing && dut.source.shared_req && dut.source.shared_ready)
     $display("ROM %0d %0d %0d %h",g,tick,dut.cursor,dut.source.shared_address);
   if(playing && dut.pending && (ready || covered || retire))$fatal(1,"hole visible");
   if(playing && dut.patch && (dut.dest>=dut.cursor || dut.tv))$fatal(1,"write alias");
'''+point)
    code=code.replace("BOARD==2 && g==970 && ppu_addr==drop_addr",
                      "g==970 && ((BOARD==2 && ppu_addr==drop_addr) || "
                      "(BOARD==3 && (ppu_addr==drop_addr || ppu_addr==drop_addr+1)))")
    if EARLY:
        code=code.replace("FIRST=(242*341","FIRST=(240*341").replace("FIRST+18*341","FIRST+20*341")
    return code


def extra(sim,wd,out,cmd):
    for lead,ps in ((6,3500),(24,0)):
        log=sim("vsim",["-c","local1220_tb",f"-gPHASE_PS={ps}","-gBOARD=3",*cmd],f"double-{lead}")
        assert "PASS1221" in log and base.rows(wd/"supply.txt")[0][6]==2
        (out/f"double-{lead}.txt").write_bytes((wd/"supply.txt").read_bytes())


if __name__=="__main__":
    EARLY="scanline_ppu>=240 && scanline_ppu<260" in (Path(sys.argv[3])/"rtl/nes.v").read_text()
    if "--late" in sys.argv:
        # Match 1221's first eligible line on otherwise identical RTL.
        sys.argv.remove("--late")
        EARLY=False
    base.bench=bench
    base.run(*map(Path,sys.argv[1:]),tail=True,extra=extra)
