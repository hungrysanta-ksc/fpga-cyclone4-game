# SPDX-License-Identifier: MIT
"""Replay unmodified PPU bus samples through the 230 collector and the slot stream."""
import argparse
import shutil
import tempfile
from pathlib import Path
from measure_nes_aperture1164 import ROOT, once, run_process

P = ROOT.parent/"probes"
TB = ROOT/"tests/nes-functional"
RTL = ROOT/"src/nes/rtl/nes_stream1206.sv"


def capture(out,questa):
    out.mkdir()
    src=P/"nes-geometry230/rtl02"
    with tempfile.TemporaryDirectory(prefix="capture1206-") as folder:
        wd=Path(folder)
        for pat in ("nes_*.sv","frame*.hex","frame*.palette"):
            for item in src.glob(pat):
                shutil.copy(item,wd)
        shutil.copy(RTL,wd)
        shutil.copy(TB/"stream1206.svh",wd)
        code=(TB/"geometry230_tb.sv").read_text()
        code=once(code,"integer tap=0,ticks=0;",'integer tap=0,ticks=0;\n `include "stream1206.svh"')
        code=once(code,"integer first,last,", "bit pending;integer first,last,")
        code=once(code,"frames++;", "wait(!pending);frames++;")
        (wd/"geometry230_tb.sv").write_text(code)
        def call(tool,*args):
            return run_process(questa/(tool+".exe"),list(args),wd,out/(tool+".log"),600)
        call("vlib","work")
        call("vlog","-sv",*[f.name for f in wd.glob("*.sv")])
        log=call("vsim","-c","geometry230_tb","-do","run -all; quit -f")
        shutil.copy(wd/"stream.txt",out)
        assert "PASS GEOMETRY230 frames=71" in log
        for f in range(905,976):
            for ext in ("cfg","wire"):
                n=f"frame{f}.{ext}"
                assert (wd/n).read_bytes()==(src/n).read_bytes(),n


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("questa",type=Path)
    args=parser.parse_args()
    capture(args.out,args.questa)
