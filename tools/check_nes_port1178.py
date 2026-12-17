# SPDX-License-Identifier: MIT
"""Audit one shared snapshot read port against the trace-coupled 1178 pair."""
import json
import shutil
import tempfile
from pathlib import Path

import run_nes_bg1178 as bg
from run_nes_bg1178 import side,pair,TB,HOST_HZ,MASTER_HZ,sha,live

BENCH=TB/"port1178.sv"


def run(a):
    source=a.out
    result=json.loads((source/"bg1178.json").read_bytes())
    dest=source/"shared02"
    dest.mkdir()
    with tempfile.TemporaryDirectory(prefix="port1178-") as temp:
        wd=Path(temp)
        for p in (bg.RTL,side.RTL,BENCH,source/"bg-seed.txt",source/"seed.txt",
                  source/"capture956.txt",source/"capture957.txt"):
            shutil.copyfile(p,wd/p.name)
        for g,path in ((956,a.capture),(957,a.second)):
            rows,seal=pair.rows.capture(path/"rows1167.txt")
            with (wd/f"shared{g}.txt").open("w") as out:
                for j,r in enumerate(rows):
                    gap=(rows[j+1]["t"] if j<223 else seal)-r["t"]
                    print(int(bool(r["cells"])),gap*HOST_HZ//MASTER_HZ,file=out)
                    if r["cells"]:
                        print(r["group"],r["column"],*(f"{x:x}" for x in r["cells"]),file=out)
        for cmd,args in [("vlib",["work"]),("vlog",["-sv",bg.RTL.name,side.RTL.name,BENCH.name]),
                         ("vsim",["-c","port1178","-do","onerror {quit -code 1}; run -all; quit -f"])]:
            log=live.run_process(a.bin/(cmd+".exe"),args,wd,dest/(cmd+".log"))
        assert "PASS PORT1178" in log
        def records(s,key):
            return [v.split() for v in s.splitlines() if v.startswith("# "+key+" ")]
        for key in ("BYTE","PLAN"):
            assert records(log,key)==records((source/"side-vsim.log").read_text(),key)
        assert records(log,"BG")==records((source/"bg-vsim.log").read_text().split("BEGIN PAIR")[1],"BG")
        audit={}
        for g in ("956","957"):
            data=(wd/f"shared{g}.hex").read_text().splitlines()
            assert b"".join(int(v,16).to_bytes(2,"little") for v in data)==(a.inputs/f"frame{g}.metadata").read_bytes()[:4096]
            tail,=[int(v[3]) for v in records(log,"TAIL") if v[2]==g]
            busy,=[int(v[4]) for v in records(log,"SHARED") if v[2]==g and v[3]=="169"]
            assert tail==result["bg"][g]["tail"] and busy<=result["producer"][g]["ticks"]+2
            row,=[v for v in records((source/"bg-vsim.log").read_text(),"ROW") if v[2:4]==[g,"22"]]
            audit[g]=dict(obj_ticks=busy,bg_ticks=int(row[4]),next_group_margin=int(row[5])-busy-int(row[4]),tail=tail)
        result["snapshot"]=dict(words=64,width=49,read_ports=1,frames=audit,
                                scope="Sequential writes before row_valid. Collector write availability assumed. Same plans, pages and side bytes.")
        result["hashes"].update({p.name:sha(p) for p in (Path(__file__),BENCH,side.RTL,side.BENCH,Path(bg.obj.__file__))})
        print(audit)
        (dest/"verified.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    run(side.args())
