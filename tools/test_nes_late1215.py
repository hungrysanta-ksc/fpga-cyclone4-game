# SPDX-License-Identifier: MIT
"""Exercise post-publication failures at both ends of the same live FIFO."""
from pathlib import Path
import sys
import tempfile
import shutil
from test_nes_sram1211 import bench,run_process,TB


def test(out,questa,board,borrowed=False):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="late1215-") as tmp:
        wd=Path(tmp)
        bench(wd)
        def sim(name,args,label):
            return run_process(questa/(name+".exe"),args,wd,out/(label+".log"),300)
        def run(tb,label,marker):
            log=sim("vsim",["-c",tb,"-do","run -all; quit -f"],label)
            assert marker in log and "** Fatal:" not in log
        modules=["nes_domain_reset124","nes_native_capture201","nes_history1211","nes_window1207",
                 "nes_split1204","nes_sram1211","nes_native_export203","nes_native_queue1191",
                 "nes_native_mailbox165","nes_native_spi165","nes_input_times1035"]
        sources=[name+".sv" for name in modules]
        for name in sources:
            shutil.copy(board/name,wd)
        for name in ("late1215_tb.sv","queue1211_tb.sv"):
            shutil.copy(TB/name,wd)
            sources.append(name)
        # The fixture uses a single expected page. Track the target from
        # the surviving display bank, never from aborted generation parity.
        bus=(TB/"window1207_bus.svh").read_text().replace("(g-905)*4096+","")
        bus=bus.replace("g<=906 && used!=4096","cold && used!=4096")
        bus=bus.replace("receipt(g-904,g[0]);","receipt(g-904,!active);")
        bus=bus.replace("repeat(4)cycle();send('h6062,1);","""repeat(4)cycle();ack_at=ticks;
   if(testing && mode==0)halt=1;
   send('h6062,1);""")
        (wd/"late_bus.svh").write_text(bus)
        host=(TB/"host1214.svh").read_text().split(" initial begin")[0]
        host=host.replace("dst_clk,reset,","dst_clk,hard,").replace("dst_clk,clk,reset,","dst_clk,clk,hard,")
        host=host.replace("spi(qmem_fault,", "spi(storage_fault[1],")
        host=host.replace("tx14[4]=op==211;", "tx14[4]=op==211 && !(testing && mode==4);")
        host=host.replace("if(receiver_fault || qmem_fault)", "if(!(testing && mode==7) && (qmem_fault || (receiver_fault && "
            "!(testing && ((mode==2 && op==209)||(mode==3 && op==211)||(mode==5 && op==210))))))")
        (wd/"spi1215.svh").write_text(host)
        sim("vlib",["work"],"library")
        opts=["+define+PACED1216"] if borrowed else []
        sim("vlog",["-sv","+define+ROWS1208",*opts,*sources,"window1207_guard_tb.sv"],"compile")
        run("queue1211_tb","stall","PASS1211 stall 401 records 4812 bytes")
        run("window1207_guard_tb","guards","PASS1207 guards")
        run("late1215_tb","late","PASS1215 late 20 cold 42" if borrowed else "PASS1215 late 8 cold 18")


if __name__=="__main__":
    test(*map(Path,sys.argv[1:4]),borrowed=sys.argv[4:]==["--borrowed"])
