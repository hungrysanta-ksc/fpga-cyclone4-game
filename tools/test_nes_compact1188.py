# SPDX-License-Identifier: MIT
import argparse
from pathlib import Path
import tempfile
import shutil
from measure_nes_aperture1164 import ROOT, run_process

p=argparse.ArgumentParser()
p.add_argument("board", type=Path)
p.add_argument("out", type=Path)
a=p.parse_args()
a.out.mkdir()
q=Path("C:/altera_standard/25.1std/questa_fse/win64")
with tempfile.TemporaryDirectory(prefix="compact1188-") as folder:
    wd=Path(folder)
    files=["nes_native_compact181.sv","nes_capture_port1188.sv","compact_port1188_tb.sv"]
    for name in files[:2]:
        shutil.copy(a.board/name,wd)
    shutil.copy(ROOT/"tests/nes-functional"/files[2],wd)
    run_process(q/"vlib.exe",["work"],wd,a.out/"library.log")
    run_process(q/"vlog.exe",["-sv",*files],wd,a.out/"compile.log")
    result=run_process(q/"vsim.exe",["-c","compact_port1188_tb","-do","run -all;quit -f"],wd,a.out/"test.log")
    assert "PASS1188 compact" in result
