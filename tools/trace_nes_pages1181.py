# SPDX-License-Identifier: MIT
"""Export payload and elapsed host cycles at both page-scanner boundaries."""
import argparse
import json
from pathlib import Path
import shutil
import struct
import tempfile

import verify_nes_direct1176 as pages


def run(a):
    a.out.mkdir()
    with tempfile.TemporaryDirectory(prefix="pages1181-") as tmp:
        wd=Path(tmp)
        allow_empty=getattr(a,"allow_empty",False)
        counts=pages.vectors(a.inputs,wd/"pages.txt",allow_empty)
        shutil.copyfile(pages.RTL,wd/pages.RTL.name)
        tb=pages.TB/"direct_pages1176.sv"
        source=tb.read_text().replace("integer step=0", "integer started; reg [7:0] observed[0:263]; integer step=0")
        source=source.replace("got<=got+1;", "observed[got]<=data; got<=got+1;")
        source=source.replace("got=0;reads=0;start=1;", "started=step;got=0;reads=0;start=1;")
        source=source.replace("   cases++;",'''   $write("PAGE %0d %0d %0d %0d ",cases,gen,step-started,got);
   for(idx=0;idx<got;idx++)$write("%02x",observed[idx]);
   $display(""); cases++;''')
        if allow_empty:
            source=source.replace("nes_direct1176 dut", "nes_direct1176 #(.ALLOW_EMPTY(1)) dut")
        (wd/tb.name).write_text(source)
        for exe,args in (("vlib",["work"]),("vlog",["-sv",pages.RTL.name,tb.name]),
                         ("vsim",["-c","direct_pages1176","-do","run -all; quit -f"])):
            log=pages.live.run_process(a.bin/(exe+".exe"),args,wd,a.out/(exe+".log"))
        accepted=sum(c["ok"] for c in counts.values())+4
        if allow_empty:
            accepted+=sum(c["unchanged"] for c in counts.values())
        assert f"PASS pages=147 accepted={accepted} refused={147-accepted}" in log
        rows=[]
        for line in log.splitlines():
            if not line.startswith("# PAGE "):
                continue
            _,_,idx,g,t,n,*payload=line.split()
            data="".join(payload)
            assert len(data)==2*int(n) and int(idx)==len(rows)
            rows.append(dict(g=int(g),cycles=int(t),payload=data))
        assert len(rows)==147
        tail_rtl=pages.RTL.parent/"nes_map_tail1181.sv"
        tail_tb=pages.TB/"map_tail1181.sv"
        with (wd/"tails.txt").open("w") as fp:
            for g in range(907,976):
                old,new=[(a.inputs/f"frame{n}.metadata").read_bytes() for n in (g-2,g)]
                tails=[struct.unpack("<512H",page[1536:2048]+page[3584:4096]) for page in (old,new)]
                print(g,int(tails[0]==tails[1]),file=fp)
                for x,y in zip(*tails):
                    print(f"{x:x} {y:x}",file=fp)
        for path in (tail_rtl,tail_tb):
            shutil.copyfile(path,wd/path.name)
        for exe,args in (("vlog",["-sv",tail_rtl.name,tail_tb.name]),
                         ("vsim",["-c","map_tail1181","-do","run -all; quit -f"])):
            log=pages.live.run_process(a.bin/(exe+".exe"),args,wd,a.out/("tail-"+exe+".log"))
        assert "PASS tails=69 cancel=2" in log
        tails=[list(map(int,line.split()[2:])) for line in log.splitlines() if line.startswith("# TAIL ")]
        assert [r[0] for r in tails]==list(range(907,976))
        for row,(g,cycles,equal) in zip(rows,tails):
            row.update(tail_cycles=cycles,tail_equal=equal)
        (a.out/"pages.json").write_text(json.dumps(rows)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("inputs","bin","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--allow-empty",action="store_true")
    run(p.parse_args())
