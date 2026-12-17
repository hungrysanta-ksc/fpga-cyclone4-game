# SPDX-License-Identifier: MIT
"""Check both 24-row page regions, bounded failures and a full retry after STOP."""
import argparse
import json
import shutil
import struct
import tempfile
from pathlib import Path

import measure_nes_pair1170 as pair
from measure_nes_direct1176 import BASE, RTL, TB, live, sha


def vectors(inputs,path,allow_empty=False):
    counts={}
    with path.open("w",encoding="ascii") as fp:
        def emit(g,x,y,kind=0):
            old,new=[struct.unpack("<768H",page) for page in (x,y)]
            ref=live.independent_reference(x,y)
            runs=struct.unpack_from("<H",ref,6)[0]&32767
            values=(len(ref)-8)//2-runs
            reason="ok" if values and values<=38 and runs<=24 else "overflow" if values else "unchanged"
            out=(struct.pack("<4H",37,g-2,g,(g%2)*32768+runs)+ref[8:])*2
            if (reason!="ok" and not (allow_empty and reason=="unchanged")) or kind:out=b""
            print(g,len(out),kind,file=fp)
            for a,b in zip(old,new):print(f"{a:x} {b:x}",file=fp)
            print(out.hex(" "),file=fp)
            return reason
        for offset in (0,2048):
            stats=counts[str(offset)]=dict(ok=0,unchanged=0,overflow=0)
            for g in range(907,976):
                pages=[(inputs/f"frame{i}.metadata").read_bytes()[offset:offset+1536] for i in (g-2,g)]
                stats[emit(g,*pages)]+=1
        x=bytes(1536)
        for cells in ([0],[767],[0,1,766,767],range(38),range(39),range(0,50,2)):
            y=bytearray(x)
            for i in cells:struct.pack_into("<H",y,i*2,0x8000+i)
            emit(1001,x,y)
        for k in (1,2,3):emit(1002,x,x[:64]+b"ab"+x[66:],k)
    return counts


def run(a):
    a.out.mkdir()
    ref=json.loads(BASE.read_bytes())
    summary=dict(areas={},retry={})
    if not a.retry_only:
        with tempfile.TemporaryDirectory(prefix="direct1176-") as tmp:
            wd=Path(tmp)
            summary["areas"]=vectors(a.inputs,wd/"pages.txt")
            tb=TB/"direct_pages1176.sv"
            for f in (RTL,tb):shutil.copyfile(f,wd/f.name)
            for cmd,args in [("vlib",["work"]),("vlog",["-sv",RTL.name,tb.name]),
                             ("vsim",["-c","direct_pages1176","-do","run -all; quit -f"])]:
                log=live.run_process(a.bin/(cmd+".exe"),args,wd,a.out/(cmd+".log"))
            assert "PASS pages=147 accepted=113 refused=34" in log
            summary["pages"]=dict(cases=147,accepted=113,refused=34,bench=sha(tb))
    if not a.pages_only:
        arm=pair.init(a,a.out/"arm")
        pair.issue(a,arm,956,a.capture)
        pair.reply(arm,956)
        pair.issue(a,arm,957,a.second)
        pending=pair.snapshot(arm)
        retries={}
        for key in (("early6","early24") if getattr(a,"early_only",False) else
                    ("early6","sealed6","early24","sealed24")):
            case=json.loads((a.link/(key+".json")).read_bytes())
            case["guards"]["stop_upload"]=case["guards"]["stop"]
            dirty=a.link/(key+"-stop")/"hidden.bin"
            assert case["guards"]["stop_upload"]==1 and case["cancel_map_bytes"]==[0,16]
            digest=sha(dirty)
            if digest not in retries:
                with tempfile.TemporaryDirectory(prefix="direct-retry-") as tmp:
                    local=Path(tmp)/"retry"
                    try:
                        retries[digest]=pair.recovery(a,arm,pending,case["lead"],case,dirty,local)
                    finally:
                        if local.exists():shutil.copytree(local,a.out/key)
            result=retries[digest]
            expected=ref["phases"][str(case["lead"])]["recovery"]
            assert json.loads(json.dumps({k:result[k] for k in expected}))==expected
            summary["retry"][key]=dict(hidden=sha(dirty),**expected)
    (a.out/"checks.json").write_text(json.dumps(summary,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin","mesen","legacy-client-trace","legacy-packets","link"):
        p.add_argument("--"+k,type=Path,required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--retry-only",action="store_true")
    mode.add_argument("--pages-only",action="store_true")
    p.add_argument("--early-only",action="store_true")
    run(p.parse_args())
