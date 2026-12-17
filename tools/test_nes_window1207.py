# SPDX-License-Identifier: MIT
"""Exercise the actual board's collector, slot selection and window, then both CPU transcripts."""
from pathlib import Path
import argparse
import shutil
import tempfile

from build_nes_window1207 import P, MODULES, ROOT
from measure_nes_aperture1164 import run_process

TB=ROOT/"tests/nes-functional"


def simulate(out,questa,board,replay,guards_only,export=False):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="window1207-") as tmp:
        wd=Path(tmp)
        def sim(exe,args,name):
            return run_process(questa/(exe+".exe"),args,wd,out/(name+".log"),1200)
        shutil.copy(TB/"window1207_bus.svh",wd)
        shutil.copy(P/"nes-stream1206/rtl01/pages.bin",wd)
        modules=MODULES.copy()
        packed=(board/"nes_side1210.sv").exists()
        if packed:
            modules.append("nes_side1210")
        shared=(board/"nes_obj1209.sv").exists()
        if export:
            assert shared
            modules.append("nes_native_export203")
        if shared:
            modules.append("nes_obj1209")
        compact=(board/"nes_rows1208.sv").exists()
        if compact:
            modules+=["nes_rows1208","nes_queue_ram1208"]
        modules+=["nes_native_frame201","nes_native_planes165","nes_patch_capture181",
                      "nes_patch_rows181","nes_native_compact181","nes_native_raster181"]
        shutil.copy(TB/"window1207_capture.svh",wd)
        old=(TB/"geometry230_tb.sv").read_text()
        top=old[:old.index(" wire query,response")]+old[old.index(" wire [63:0] data;"):old.index(" wire exporter_release")]
        top+=' reg [106:0] stimulus[0:233*341-1];reg [191:0] palfile[0:0];\n`include "window1207_capture.svh"\n'
        (wd/"driver.sv").write_text(top)
        for pat in ("frame*.hex","frame*.palette"):
            for src in (P/"nes-geometry230/rtl02").glob(pat):
                shutil.copy(src,wd)
        if replay:
            shutil.copy(TB/"window1207_mirror.svh",wd)
            for lead in (() if guards_only else (6,24)):
                shutil.copy(replay/f"trace{lead}.txt",wd)
        sources=[m+".sv" for m in modules]
        for filename in sources:
            shutil.copy(board/filename,wd)
        # 1194 Quartus accepts the forward reference, vlog needs declaration first.
        raster=wd/"nes_native_raster181.sv"
        code=raster.read_text()
        line=" assign column1187={line_v[10],line_v[4:0]};"
        assert code.count(line)==1
        raster.write_text(code.replace(line,"").replace(" wire line_start=",line+"\n wire line_start="))
        sim("vlib",["work"],"library")
        opts=["+define+TRANSCRIPT"] if replay else []
        if packed:
            opts.append("+define+SLOTS1210")
            shutil.copy(TB/"side1210_check.svh",wd)
        if export:
            opts.append("+define+EXPORT1209")
        if shared:
            opts.append("+define+OBJ1209")
        if compact:
            opts.append("+define+ROWS1208")
            shutil.copy(TB/"window1208_checks.svh",wd)
        shutil.copy(TB/"window1207_guard_tb.sv",wd)
        checks=[]
        if compact:
            checks=["mask1208_tb.sv","stream1206_guard_tb.sv"]
            for bench in checks:
                shutil.copy(TB/bench,wd)
        if shared:
            shutil.copy(TB/"obj1209_tb.sv",wd)
            checks.append("obj1209_tb.sv")
        if packed:
            shutil.copy(TB/"slots1210_tb.sv",wd)
            checks.append("slots1210_tb.sv")
        sim("vlog",["-sv",*opts,*sources,"driver.sv","window1207_guard_tb.sv",*checks],"compile")
        for bench,success in zip(checks,["PASS1208 masks 2105344","PASS1206 stop","PASS1209 arbitration","PASS1210 choices=640 bytes=1024"]):
            unit=Path(bench).stem
            check=sim("vsim",["-c",unit,"-do","run -all; quit -f"],unit)
            if success not in check:
                raise RuntimeError(f"missing {success} in {unit}.log")
        guards=sim("vsim",["-c","window1207_guard_tb","-do","run -all; quit -f"],"guards")
        assert "PASS1207 guards" in guards
        if guards_only:
            return
        log=sim("vsim",["-c","geometry230_tb","-do","run -all; quit -f"],"capture")
        assert "PASS1207 capture" in log
        shutil.copy(wd/"collected.txt",out)
        if replay:
            assert "PASS1207 bus" in log


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("out","questa","board"):
        p.add_argument(k,type=Path)
    p.add_argument("--replay",type=Path)
    p.add_argument("--guards-only",action="store_true")
    p.add_argument("--export",action="store_true")
    a=p.parse_args()
    simulate(a.out,a.questa,a.board,a.replay,a.guards_only,a.export)
