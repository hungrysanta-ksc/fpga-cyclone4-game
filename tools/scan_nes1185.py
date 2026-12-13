# SPDX-License-Identifier: MIT
"""Record byte-level journals after the physical capture-port read grant."""
import argparse
import tempfile
import shutil
from pathlib import Path
from measure_nes_aperture1164 import ROOT,run_process


def run(out, pages, tools, receipts):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="lease1185-") as tmp:
        simulate(out,pages,tools,Path(tmp),receipts)


def simulate(out,pages,tools,wd,receipts):
    raw=pages.read_bytes()
    assert len(raw)==71*4096
    (wd/"pages.hex").write_text(raw.hex("\n"))
    def execute(tool,args,name):
        return run_process(tools/(tool+".exe"),args,wd,out/(name+".log"))
    for name in ("src/nes/rtl/nes_capture_delta1185.sv","tests/nes-functional/capture_delta1185_tb.sv"):
        shutil.copy(ROOT/name,wd)
    execute("vlib",["work"],"library")
    execute("vlog",["-sv","nes_capture_delta1185.sv",
                    "capture_delta1185_tb.sv"],"build")
    for phase in (0,1):
        args=[]
        if receipts:
            shutil.copy(receipts/f"phase{phase+1}"/"events",wd/"events.txt")
            args=["+RECEIPTS=events.txt"]
        msg=execute("vsim",["-c","capture_delta1185_tb",f"+PHASE={phase}",*args,"-do",
                            "onerror {quit -code 1};run -all;quit -f"],f"scan{phase}")
        assert "PASS1185" in msg
        shutil.copy(wd/"journal.txt",out/f"journal{phase}.txt")
        shutil.copy(wd/"commit.txt",out/f"commit{phase}.txt")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("out","pages","tools"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--receipts",type=Path)
    a=p.parse_args();run(a.out.resolve(),a.pages,a.tools,a.receipts)
