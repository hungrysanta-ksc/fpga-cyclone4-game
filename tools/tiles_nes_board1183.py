# SPDX-License-Identifier: MIT
"""Replay recorded plans through the board's shared CHR port; check bytes against the native planner."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import measure_nes_aperture1164 as aperture
from measure_nes_live1166 import dump
from run_nes_geometry230 import ROM_SHA


def prepare(a):
    assert aperture.sha(a.rom)==ROM_SHA
    probes=aperture.ROOT.parent/"probes"
    original=probes/"nes-delta231/test07"
    gcc=Path("C:/altera_standard/25.1std/questa_fse/gcc-7.4.0-mingw64vc16/bin/gcc.exe")
    env=dict(os.environ,PATH=str(gcc.parent)+os.pathsep+os.environ["PATH"])
    with tempfile.TemporaryDirectory(prefix="plan1183-") as temp:
        wd=Path(temp)
        for pattern in ("*.c","*.h","*.inc","palette.bin"):
            for p in original.glob(pattern):
                shutil.copy(p,wd)
        host=wd/"host.c"
        s=host.read_text()
        anchor='newbytes+=unit;return true;'
        assert s.count(anchor)==1
        host.write_text(s.replace(anchor,r'''FILE *t=fopen("tiles.txt","a");assert(t);
 fprintf(t,"%u %u %u %u %u %u",q->generation,q->kind,q->slot,q->tag,q->mask,unit);
 for(unsigned i=0;i<16;i++)fprintf(t," %u",q->row[i]);
 for(unsigned i=0;i<8;i++)fprintf(t," %u",q->alt[i]);
 for(unsigned i=0;i<unit;i++)fprintf(t," %u",out[i]);
 fprintf(t,"\n");fclose(t);newbytes+=unit;return true;'''))
        files=[p.name for p in wd.glob("*.c")]
        subprocess.run([gcc,"-std=c11","-O2",*files,"-o","host.exe"],cwd=wd,env=env,check=True)
        with (a.out/"planner.log").open("wb") as log:
            subprocess.run([wd/"host.exe",probes/"nes-geometry230/rtl02",a.rom,"905","975",original],
                           cwd=wd,env=env,check=True,stdout=log)
        for g in range(905,976):
            assert (wd/f"frame{g}.metadata").read_bytes()==(original/f"frame{g}.metadata").read_bytes()
            assert (wd/f"frame{g}.plans").read_bytes()==(original/f"frame{g}.plans").read_bytes()
        shutil.copyfile(wd/"tiles.txt",a.out/"tiles.txt")
    dump(a.out/"chr.hex",a.rom.read_bytes()[16+262144:])


def run(a):
    a.out.mkdir()
    prepare(a)
    with tempfile.TemporaryDirectory(prefix="sim1183-") as temp:
        wd=Path(temp)
        for name in ("tiles.txt","chr.hex"):
            shutil.copy(a.out/name,wd)
        code=aperture.BENCH.read_text()
        shared=code[code.index(" wire tv, tr"):code.index(" reg [23:0] address=")]
        shared=shared[:shared.index('`ifdef LIVE1166')]+shared[shared.index('`endif',shared.index('`ifdef LIVE1166'))+6:]
        shared=shared.replace(".plan_alt_mask(8'd0),.plan_alt_tags(112'd0)",".plan_rows(rows),.plan_mask(mask),.plan_alt_mask(altmask),.plan_alt_tags(alt)")
        (wd/"source.svh").write_text(shared)
        src=aperture.ROOT/"tests/nes-functional/map_tiles1183_tb.sv"
        shutil.copy(src,wd)
        mods=[]
        for name in aperture.MODULES[:4]:
            p=a.board/(name+".sv")
            shutil.copy(p,wd);mods.append(p.name)
        proc=aperture.run_process
        proc(a.bin/"vlib.exe",["work"],wd,a.out/"vlib.log")
        proc(a.bin/"vlog.exe",["-sv","+define+LIVE1166",*mods,src.name],wd,a.out/"vlog.log")
        for phase,ps in ((6,3500),(24,0)):
            msg=proc(a.bin/"vsim.exe",["-c","map_tiles1183_tb",f"-gPHASE_PS={ps}","-do",
                     "onerror {quit -code 1}; run -all; quit -f"],wd,a.out/f"tiles{phase}.log")
            assert "PASS TILES" in msg
            shutil.copy(wd/"ready.txt",a.out/f"ready{phase}.txt")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("rom","out","board","bin"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
