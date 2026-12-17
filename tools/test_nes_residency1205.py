# SPDX-License-Identifier: MIT
"""Replay the 1204 target-bank sequence with real shared-port tile generation."""
import argparse
from pathlib import Path
import shutil
import tempfile

import measure_nes_aperture1164 as hw
from report_nes_split1204 import scene, load_pages, rows, RTL, TB

P = hw.ROOT.parent/"probes"
HISTORY = P/"nes-split1204/rtl04/results.txt"
FILTER = RTL.with_name("nes_residency1205.sv")
BENCH = TB.with_name("residency1205_tb.sv")


def demands(path):
    _, needed, _ = scene(P,*load_pages(P)[1:])
    with path.open("w") as f:
        for stride,g,bank,*_ in rows(HISTORY):
            if stride not in (1,2):
                continue
            print(stride,g,bank,len(needed[g]),file=f)
            for (_,s),(key,data) in sorted(needed[g].items()):
                kind,tag,mask,*fields = key
                print(kind,s,tag,mask,len(data),*fields,*data,file=f)


def run(out, questa, board):
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="nes1205-") as tmp:
        wd = Path(tmp)
        def sim(tool,args,name):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(name+".log"),360)

        demands(wd/"demands.txt")
        shutil.copyfile(P/"nes-share1184/source02/cold.bin",wd/"pages.bin")
        shutil.copy(P/"nes-board1183/tiles02/chr.hex",wd)
        code = hw.BENCH.read_text()
        shared = code[code.index(" wire tv, tr"):code.index(" reg [23:0] address=")]
        shared = shared[:shared.index("`ifdef LIVE1166")]+shared[shared.index("`endif")+6:]
        shared = hw.once(shared,".plan_alt_mask(8'd0),.plan_alt_tags(112'd0)",
                         ".plan_rows(rows),.plan_mask(mask),.plan_alt_mask(altmask),.plan_alt_tags(alt)")
        shared = hw.once(shared,"core_request=core_ready","core_request=CONTEST && core_ready")
        # Always preserve qualified ROM slots, even when CPU requests are disabled.
        (wd/"source.svh").write_text(shared)
        files = [board/(name+".sv") for name in hw.MODULES[:4]]+[FILTER,BENCH,RTL]
        for f in files:
            shutil.copy(f,wd)
        # Tap the checked beats of the original map journal without changing its contract.
        trace = hw.once(TB.read_text(),"integer cycles=0",'integer logfd; initial logfd=$fopen("map.txt","w");\n integer cycles=0')
        trace = hw.once(trace,"seen[address]<=1;",'''seen[address]<=1;
     if((stride==1||stride==2) && !cold)
       $fdisplay(logfd,"%0d %0d %05x %05x %0d",stride,g,record,expected,chunk_end);''')
        (wd/TB.name).write_text(trace)
        sim("vlib",["work"],"library")
        sim("vlog",["-sv","+define+LIVE1166",*(p.name for p in files),TB.name],"compile")
        assert "PASS1204" in sim("vsim",["-c","split1204_tb","-do","run -all; quit -f"],"map")
        assert HISTORY.read_bytes()==(wd/"results.txt").read_bytes()
        shutil.copy(wd/"map.txt",out)
        for lead,ps in ((6,3500),(24,0)):
            for contest in (1,0):
                name = f"tiles{lead}-{contest}"
                msg = sim("vsim",["-c","residency1205_tb",f"-gPHASE_PS={ps}",f"-gCONTEST={contest}",
                                  "-do","run -all; quit -f"],name)
                assert "PASS1205" in msg
                shutil.copy(wd/"tiles.txt",out/(name+".txt"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("questa",type=Path)
    parser.add_argument("--board",type=Path,default=P/"nes-board1194/fit08/inputs")
    args = parser.parse_args()
    run(args.out,args.questa,args.board)
