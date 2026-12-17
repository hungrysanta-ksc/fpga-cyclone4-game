# SPDX-License-Identifier: MIT
"""Re-run the 69-list RAM test through the sequential OAM interface."""
from pathlib import Path
import sys,shutil,tempfile
from check_nes_list1241 import stimulus,TB,run_process,guards


def driver(wd,board):
    path=Path(__file__).resolve().parents[1]/"src/nes/rtl"
    for name in ("nes_list1241.svh","nes_oam1242.svh"):
        assert (path/name).read_text() in (board/"nes_port1207.sv").read_text()
        shutil.copy(path/name,wd)
    shutil.copy(board/"nes_side1210.sv",wd)
    shutil.copy(TB/"oam1242_tasks.svh",wd)
    s=(TB/"list1241_tb.sv").read_text()
    s=s.replace(" nes_side1210 side", """ bit tile_covered,read_n=1,write_n=1,busy=1;
 integer checked_bytes=0;
 `include "nes_oam1242.svh"
 nes_side1210 side""").replace(":address[9:2]",":oam_hit ? oam_index_read:address[9:2]")
    s=s.replace(" initial begin", ' `include "oam1242_tasks.svh"\n initial begin')
    s=s[:s.index("      // Read the real")]+"      if(g!=906)test_tail();\n"+s[s.index("      if(g==970)"):]
    s="".join(line for line in s.splitlines(keepends=True) if "OAM1241 active=" not in line)
    (wd/"list1241_tb.sv").write_text(s)


def check(out,questa,board):
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        count=stimulus(out.parent/"cpu03",wd/"slots.txt")
        driver(wd,board)
        def sim(tool,args):
            return run_process(questa/(tool+".exe"),args,wd,out/(tool+".log"),300)
        sim("vlib",["work"])
        sim("vlog",["-sv","nes_side1210.sv","list1241_tb.sv"])
        log=sim("vsim",["-c","list1241_tb","-do","run -all; quit -f"])
        assert f"PASS1241 screens=69 reads={count}" in log
        assert "PASS1242 tail=3948 faults=10 hide=128" in log and "** Fatal:" not in log
    guards(out/"guards",questa,board,prefix=216)


if __name__=="__main__":
    check(*map(Path,sys.argv[1:4]))
