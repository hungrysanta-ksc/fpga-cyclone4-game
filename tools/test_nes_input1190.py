# SPDX-License-Identifier: MIT
"""Directed capacity, wrap and partial reset checks for the record FIFO."""
import argparse
from pathlib import Path
import shutil
import tempfile
from measure_nes_aperture1164 import ROOT, run_process


def main():
    p=argparse.ArgumentParser()
    p.add_argument("board",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--external-queue",action="store_true")
    args=p.parse_args()
    args.out.mkdir()
    board=args.board.resolve()
    q=Path("C:/altera_standard/25.1std/questa_fse/win64")
    with tempfile.TemporaryDirectory(prefix="queue1190-") as temp:
        work=Path(temp)
        files=["nes_domain_reset124.sv","nes_native_queue1190.sv","input_queue1190_tb.sv"]
        top="input_queue1190_tb"
        if args.external_queue:
            top="input_queue1191_tb"
            files=["nes_domain_reset124.sv","nes_native_mailbox165.sv","nes_native_queue1191.sv",top+".sv"]
        for name in files[:-1]:shutil.copy(args.board/name,work)
        shutil.copy(ROOT/"tests/nes-functional"/files[-1],work)
        run_process(q/"vlib.exe",["work"],work,args.out/"library.log")
        run_process(q/"vlog.exe",["-sv",*files],work,args.out/"compile.log")
        log=run_process(q/"vsim.exe",["-c",top,"-do","run -all;quit -f"],work,args.out/"unit.log")
        if ("PASS1191 input ring" if args.external_queue else "PASS1190 full queue") not in log:raise RuntimeError("queue regression failed")
        for image in ("sink-program.hex","list1186.hex"):
            shutil.copy(board/image,work)
        test="input_snapshot1190_tb.sv"
        shutil.copy(ROOT/"tests/nes-functional"/test,work)
        run_process(q/"vlog.exe",["-sv","-y",str(board),"+libext+.sv+.v","C:/altera_lite/25.1std/quartus/eda/sim_lib/altera_mf.v",test],work,args.out/"snapshot-compile.log")
        log=run_process(q/"vsim.exe",["-c","input_snapshot1190_tb","-do","run -all;quit -f"],work,args.out/"snapshot.log")
        if "PASS1190 superseded" not in log:raise RuntimeError("new capture incorrectly retained the old snapshot")


if __name__=="__main__":main()
