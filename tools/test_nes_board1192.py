# SPDX-License-Identifier: MIT
"""Run against the exact staged board sources using the project Questa FLOAT wrapper."""
import argparse
from pathlib import Path
import tempfile
from measure_nes_aperture1164 import run_process, ROOT

BENCH = ROOT / "tests/nes-functional"
QUESTA = Path("C:/altera_standard/25.1std/questa_fse/win64")


def plan_bench(work):
    # Later plan revisions use a registered single-row read port and 14-bit tags.
    s = (BENCH/"plan569_tb.sv").read_text()
    for old, new in [
        ("wire [12:0] plan_tag;wire [103:0] plan_alt_tags;", """wire [13:0] plan_tag;wire [111:0] plan_alt_tags;
 wire hint,plan_closed,witness_host,witness_reject,plan_short;wire [13:0] hint_tag;
 wire [7:0] hint_mask;wire hint_ready=0;reg [2:0] next_alt_row=0;"""),
        ("if(full)for(int i=0;i<8;i++)if(plan_alt_tags[i*13+:13]!==slot-1+16+i*2)$fatal(1,\"alt payload\");",
         """if(full)for(int i=0;i<8;i++)begin
     next_alt_row=i;@(negedge nes_clk);
     if(plan_alt_tags[13:0]!==slot-1+16+i*2)$fatal(1,"alt payload");
   end""")]:
        if s.count(old)!=1:
            raise ValueError(old)
        s=s.replace(old,new)
    p=work/"plan569_tb.sv"
    p.write_text(s)
    return p


def verify(board, out):
    out.mkdir(parents=True)
    modules=["nes_domain_reset124","nes_native_mailbox206","nes_e9_scan914",
             "nes_plan_batch206","nes_row_spool1189","nes_native_export203","nes_capture_lease201"]
    with tempfile.TemporaryDirectory(prefix="sim1192-") as tmp:
        work=Path(tmp)
        files=[board/(name+".sv") for name in modules]
        cases=[("input_lease1192_tb",BENCH/"input_lease1192_tb.sv","PASS1192",()),
               ("spool1189_tb",BENCH/"spool1189_tb.sv","PASS1189",()),
               ("plan569_tb",plan_bench(work),"PASS569",()),
               ("plan569_tb",plan_bench(work),"PASS569",("+SHIFT",))]
        if (board/"nes_snapshot1192.sv").exists():
            files.extend(board/(n+".sv") for n in ["nes_snapshot1192","nes_native_mailbox165"])
            cases[0]=(cases[0][0],cases[0][1],cases[0][2],("+strict_successor","+independent_collector"))
            cases.extend(("snapshot1192_tb",BENCH/"snapshot1192_tb.sv","PASS1192 snapshots",args)
                         for args in [(),("+SHIFT",)])
        run_process(QUESTA/"vlib.exe",["work"],work,out/"vlib.log")
        run_process(QUESTA/"vlog.exe",["-sv",*files,*dict.fromkeys(row[1] for row in cases)],work,out/"vlog.log")
        for unit,_,marker,args in cases:
            log=out/(unit+("-shift" if "+SHIFT" in args else "")+".log")
            text=run_process(QUESTA/"vsim.exe",["-c","-t","1ps","-do","run -all; quit -f",unit,*args],work,log)
            if marker not in text:
                raise RuntimeError(f"Missing {marker} in {log}")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("board",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    verify(a.board.resolve(),a.out.resolve())
