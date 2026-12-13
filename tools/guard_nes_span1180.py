# SPDX-License-Identifier: MIT
"""Stop after each distinct, runtime-selected 957 map range and inspect both banks."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def pages(script):
    def bank(name):
        m=re.search(r"^local "+name+r'=\{"([0-9a-f]+)","([0-9a-f]+)"\}',script,re.M)
        assert m
        return bytes.fromhex(m.group(2))
    old,new=bank("OLD"),bank("NEW")
    assert len(old)==len(new)==1536
    # Determine completed spans from changed words in the final map, not
    # from the program cursor, its length tests or issued PPU addresses.
    changed=[k for k in range(0,1536,2) if old[k:k+2]!=new[k:k+2]]
    spans=[]
    for k in changed:
        if spans and spans[-1][1]==k:spans[-1][1]+=2
        else:spans.append([k,k+2])
    assert len(changed)==38 and len(spans)==24
    return old,new,spans


def run(a):
    a.out.mkdir()
    report={}
    for lead in (6,24):
        key="early"+str(lead)
        src=a.source/(key+"-stop")
        base=(src/"test.lua").read_text()
        old,new,spans=pages(base)
        expected=bytearray(old)
        cases=[]
        with tempfile.TemporaryDirectory(prefix="stop1180-") as tmp:
            wd=Path(tmp)
            shutil.copyfile(src/"pilot.sfc",wd/"pilot.sfc")
            for n,(left,right) in enumerate(spans,1):
                expected[left:right]=new[left:right]
                code=re.sub(r'local BASE="[^"]+"','local BASE="'+wd.as_posix()+'/"',base)
                code=code.replace('and OPEN==1 then return 0','and OPEN=='+str(n)+' then return 0')
                code=code.replace('FAULT=="stop" and 1 or 0','FAULT=="stop" and '+str(n)+' or 0')
                # Compare every byte of the hidden page below. The standard
                # harness continues to check both preceding ACK and front bank.
                code=code.replace('assert(x==byte(updated and NEW[i] or OLD[i],k),"map "..k)',
                                  'if normal then assert(x==byte(NEW[i],k)) end')
                (wd/"test.lua").write_text(code)
                for name in ("hidden.bin","timing.txt"):
                    (wd/name).unlink(missing_ok=True)
                with (a.out/(key+f"-{n}.log")).open("wb") as log:
                    p=subprocess.run([str(a.mesen),"--testRunner",str(wd/"test.lua"),str(wd/"pilot.sfc"),
                        "--timeout=20","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                        "--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                        timeout=40,creationflags=subprocess.CREATE_NO_WINDOW,
                        env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                assert p.returncode==0 and (wd/"hidden.bin").read_bytes()==expected,(key,n)
                timer=list(map(int,(wd/"timing.txt").read_text().splitlines()[1].split(",")))
                assert timer[3:6]==[-1,-1,-1] and timer[-1]==n
                cases.append(hashlib.sha256(expected).hexdigest())
        report[key]=cases
        print(key,len(cases),flush=True)
    assert report["early6"]==report["early24"] and len(set(report["early6"]))==24
    (a.out/"stops.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("source","out","mesen"):p.add_argument(key,type=Path)
    run(p.parse_args())
