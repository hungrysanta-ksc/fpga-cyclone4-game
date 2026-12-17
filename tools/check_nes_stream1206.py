# SPDX-License-Identifier: MIT
"""Run the row-ordered double-read journal on the FPGA-generated pages."""
import argparse
from pathlib import Path
import shutil
import tempfile
from capture_nes_stream1206 import RTL as STREAM
from test_nes_stream1206 import collect, hw, TB, RTL, SPLIT, HISTORY
from report_nes_lease1185 import CLOCK


def scan(out,questa,source,rtl):
    frames,_=collect(source)
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="row1206-") as temp:
        wd=Path(temp)
        shutil.copy(rtl/"pages.bin",wd)
        assert (wd/"pages.bin").read_bytes()==b"".join(t[1] for t in frames.values())
        with (out/"deadlines.txt").open("w") as fp:
            for line in (source/"stream.txt").read_text().splitlines():
                kind,*fields=line.split()
                if kind=="B":
                    g=int(fields[0])
                    last=[0]*32
                    received=[0]*32
                elif kind=="M":
                    at,word=map(int,fields[:2])
                    row=(word>>5)&31
                    received[row]+=1
                    assert at>last[row] and received[row]<=33
                    last[row]=at
                elif kind=="E":
                    assert all(v in (0,33) for v in received)
                    seal=int(fields[1])
                    # An unseen row may still be written until final seal.
                    for r,t in enumerate(last):
                        print(g,r,((t or seal)*84000000+CLOCK-1)//CLOCK+3,file=fp)
        shutil.copy(out/"deadlines.txt",wd)
        for p in (RTL,SPLIT,TB/"stream1206_tb.sv"):
            shutil.copy(p,wd)
        def sim(tool,args,name):
            return hw.run_process(questa/(tool+".exe"),args,wd,out/(name+".log"),180)
        sim("vlib",["work"],"library")
        shutil.copy(STREAM,wd)
        shutil.copy(TB/"stream1206_guard_tb.sv",wd)
        sim("vlog",["-sv",STREAM.name,"stream1206_guard_tb.sv",RTL.name,SPLIT.name,"stream1206_tb.sv"],"compile")
        for tb,mark in (("stream1206_guard_tb","PASS1206 stop"),("split1204_tb","PASS1204"),("stream1206_tb","PASS1206 rows")):
            assert mark in sim("vsim",["-c",tb,"-do","run -all; quit -f"],tb)
        assert (wd/"results.txt").read_bytes()==HISTORY.read_bytes()
        shutil.copy(wd/"ordered.txt",out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("out","questa","source","rtl"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    scan(a.out,a.questa,a.source,a.rtl)
