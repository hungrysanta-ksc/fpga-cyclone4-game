# SPDX-License-Identifier: MIT
"""Drive the snapshot/comparison RTL from actual emulated PPU reverse-DMA writes."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from measure_nes_direct1176 import RTL, TB, live


def run(a):
    a.out.mkdir()
    cases=[]
    status={}
    with tempfile.TemporaryDirectory(prefix="rtl1182-") as tmp:
        wd=Path(tmp)
        with (wd/"verify.txt").open("w",encoding="ascii") as fp:
            def add(key,g,side,variant,data,passed,swap=False):
                o=(side-1)*2048
                old,new=[(a.inputs/f"frame{i}.metadata").read_bytes() for i in (g-2,g)]
                assert len(data)==1536 and old[o:o+1536]==new[o:o+1536]
                regions=(2048,0) if swap else (0,2048)
                if swap:
                    side=3-side
                print(g,side,variant,int(passed),file=fp)
                for offset in regions:
                    for i in range(offset,offset+1536,2):
                        print(old[i:i+2][::-1].hex(),new[i:i+2][::-1].hex(),file=fp)
                print(data.hex(" "),file=fp)
                cases.append((key,g,1 if passed else 2))
            for d in sorted(a.series.glob("empty-*")):
                key=d.name
                status[key]={}
                lines=(d/"readback.txt").read_text().splitlines()
                for i in range(0,len(lines),3):
                    _,g,bank,side=lines[i].split()
                    g,bank,side=map(int,(g,bank,side))
                    assert bank==g%2 and side in (1,2)
                    data=bytes.fromhex(lines[i+1])
                    passed=lines[i+2]=="END 1"
                    add(key,g,side,2 if not passed and "-stop-" in key else 0,data,passed)
                    if i==0 and key=="empty-ok-6":
                        add(None,g,side,0,data,True,swap=True)
                        for variant in (3,4,5,6):
                            add(None,g,side,variant,data,False)
        sources=[RTL,RTL.with_name("nes_map_verify1182.sv"),TB/"map_verify1182.sv"]
        for f in sources:
            shutil.copyfile(f,wd/f.name)
        for exe,args in (("vlib",["work"]),("vlog",["-sv",*(f.name for f in sources)]),
                         ("vsim",["-c","map_verify1182","-do","run -all; quit -f"])):
            log=live.run_process(a.bin/(exe+".exe"),args,wd,a.out/(exe+".log"))
        assert f"PASS readbacks={len(cases)}" in log
        results=[line.split()[-1] for line in log.splitlines() if line.startswith("# RESULT ")]
        for (key,g,expected),value in zip(cases,results,strict=True):
            assert int(value)==expected
            if key:
                status[key][g]=int(value)
    (a.out/"feedback.json").write_text(json.dumps(status,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","series","inputs","bin"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
