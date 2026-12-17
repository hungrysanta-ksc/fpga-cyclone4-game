# SPDX-License-Identifier: MIT
"""Differential test of the actual 1212 SRAM queue, mailbox and SPI encoder."""
import sys
import shutil
import tempfile
from pathlib import Path
from test_nes_window1207 import TB,P
from measure_nes_aperture1164 import run_process


def check(out,questa,board,augment=None):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="borrow1212-") as tmp:
        wd=Path(tmp)
        def sim(exe,args,log):
            return run_process(questa/(exe+".exe"),args,wd,out/(log+".log"),180)
        modules=["nes_sram1211","nes_native_mailbox165","nes_native_queue1191",
                 "nes_input_times1035","nes_geometry_sender653","nes_native_spi165"]
        files=[m+".sv" for m in modules]
        for filename in files:
            shutil.copy(board/filename,wd)
        old=(P/"nes-window1211/fit02/inputs/nes_native_spi165.sv").read_text()
        (wd/"old.sv").write_text(old.replace("module nes_native_spi165","module nes_spi1211_reference"))
        for name in ("sram1211_model.svh","borrow1212_tb.sv","queue1211_tb.sv"):
            shutil.copy(TB/name,wd)
        if augment:
            augment(wd)
        sim("vlib",["work"],"library")
        sim("vlog",["-sv",*files,"old.sv","queue1211_tb.sv","borrow1212_tb.sv"],"compile")
        for test,name,marker in (("queue1211_tb","stall","PASS1211 stall 401 records 4812 bytes"),
                                 ("borrow1212_tb","wire","PASS1213 SPI" if augment else "PASS1212 SPI blocks=5")):
            text=sim("vsim",["-c",test,"-do","run -all; quit -f"],name)
            assert marker in text and "** Fatal:" not in text


if __name__=="__main__":
    check(*map(Path,sys.argv[1:]))
