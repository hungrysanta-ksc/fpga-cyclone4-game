# SPDX-License-Identifier: MIT
"""Apply live main-loop E1 to the fitted bridge after cancelling an old head."""
from pathlib import Path
import sys,shutil,tempfile
from test_nes_sram1211 import run_process
from test_nes_resident1245 import prepare,once


def test(out,questa,board,arm):
    out.mkdir()
    count=len((arm/"expected.txt").read_text().splitlines())
    assert count>0
    with tempfile.TemporaryDirectory() as t:
        wd=Path(t)
        units=("nes_domain_reset124 nes_e0_store1194 nes_sink_spi165 nes_sink_bus165 "
               "nes_sink_bridge165 nes_menu_reply nes_display1010 nes_screen_status151 nes_direct206 nes_capture_lease201 nes_native_mailbox165").split()
        files=[n+".sv" for n in units]
        for n in files+["sink-program.hex"]:shutil.copy(board/n,wd)
        for n in ["expected.txt","wire.txt"]:shutil.copy(arm/n,wd)
        tb=wd/"restart1244_tb.sv"
        shutil.copy(Path("tests/nes-functional")/tb.name,tb)
        prepare(tb,board)
        s=tb.read_text().replace("count<=112","count<="+str(count)).replace("packets=112","packets="+str(count))
        # Test the ARM's first E0 against the held state, before stop_read.
        s=once(s,"repeat(4)begin","repeat(5)begin")
        s=once(s,"  fetch('h6001,128);\n  command();if(!hold",
                 "  command();if(rx[2]!==16)$fatal(1);\n  fetch('h6001,128);\n  command();if(!hold")
        files.append("nes_cold1246.sv")
        shutil.copy(Path("tests/nes-functional")/files[-1],wd)
        lease=Path("tests/nes-functional/lease1246.svh").read_text()
        s=once(s," task automatic wait_c",lease+"\n task automatic wait_c")
        s=once(s,'$fatal(1,"not empty");',
               '$fatal(1,"not empty");\n  submit_frame();submit_frame();drain=0;')
        s=once(s,"if(rx[7]==1)retired++;",
               "if(rx[7]==1)begin retired++;check_release();end")
        s=once(s,"  stop=1;wait_c(10);fetch", "  bad_owner();\n  stop=1;wait_c(10);fetch")
        tb.write_text(s)
        for name,args in [("vlib",["work"]),("vlog",["-sv",*files,tb.name]),
                          ("vsim",["-c","restart1244_tb","-do","run -all; quit -f"])]:
            log=run_process(questa/(name+".exe"),args,wd,out/(name+".log"),300)
        for f in ["busy.txt","feedback.txt","egress.tsv"]:shutil.copy(wd/f,out)
        assert "PASS1246 cold=3" in log and "GUARD1246 blocked_stop=1" in log
        assert f"PASS1244 packets={count} " in log and "** Fatal:" not in log
        assert (out/"egress.tsv").read_text()==(arm/"arrivals.tsv").read_text()
        assert len((out/"feedback.txt").read_text().splitlines())==count+5
        print("FPGA",count,"packets")


if __name__=="__main__":
    test(*map(Path,sys.argv[1:]))
