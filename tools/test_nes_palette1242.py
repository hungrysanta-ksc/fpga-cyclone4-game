# SPDX-License-Identifier: MIT
"""Check palette equivalence against the uncompressed rasterizer."""
from pathlib import Path
import shutil
import sys
import tempfile
from test_nes_sram1211 import TB,run_process


def check(out,questa,board,ref):
    out.mkdir()
    with tempfile.TemporaryDirectory() as t:
        wd=Path(t)
        def sim(tool,args):
            return run_process(questa/(tool+".exe"),args,wd,out/(tool+".log"),300)
        src="nes_native_raster181.sv"
        for folder,name in ((board,src),(ref,"ref.sv")):
            code=(folder/src).read_text()
            if name=="ref.sv":
                code=code.replace("module nes_native_raster181","module reference1242")
            assign=next(s for s in code.splitlines() if "assign column1187=" in s)
            (wd/name).write_text(code.replace(assign,"").replace(" wire line_start=",assign+"\n wire line_start="))
        shutil.copy(TB/"palette1242_tb.sv",wd)
        sim("vlib",["work"])
        sim("vlog",["-sv",src,"ref.sv","palette1242_tb.sv"])
        s=sim("vsim",["-c","palette1242_tb","-do","run -all; quit -f"])
        assert "PASS1242 palette=39 rows=8736 early=1" in s and "** Fatal:" not in s


if __name__=="__main__":
    check(*map(Path,sys.argv[1:5]))
