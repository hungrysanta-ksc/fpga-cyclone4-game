"""Collect 165 latch changes and PPU samples from the matching ROM revisions."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zlib import crc32
from test_fire1081 import MESEN, TESTS
from prepare_cart1089 import OUT
from test_cart1089 import CASES


def trace(path,name,chapter=False):
    with tempfile.TemporaryDirectory(prefix="sh2-ref-") as folder:
        work=Path(folder)
        src=(TESTS/"fire1081.lua").read_text()
        # Also sample the upper ROM window in the earlier v0.1.0 intro route.
        src=src.replace("frame~=299 and frame~=599","frame~=265 and frame~=299 and frame~=599")
        src=src.replace("if TRACE and frame==299 then","if TRACE and frame==265 then")
        src=src.replace("3 012c", "3 010a").replace("elseif TRACE and frame==599 then",
            "elseif TRACE and frame==299 then tape:write('3 012c 0\\n')\n  elseif TRACE and frame==599 then")
        src=src.replace("base=0x220000","base=0x23b000")
        if not chapter:
            src=src.replace("frame>=60 and frame<1700 and frame%100<45","frame>200 and frame%241<5")
            src=src.replace("frame>=65 and frame%70>=45,b=frame>=550 and frame<=650","frame>310 and frame%97<5")
        lua=work/"collect.lua"
        lua.write_text("ROOT="+json.dumps(work.as_posix())+"\nPLAY=true\nTRACE=true\n"+src)
        with (OUT/f"{name}-ref.log").open("wb") as log:
            subprocess.run([MESEN,"--testRunner",lua,path,"--timeout=150","--doNotSaveSettings",
                "--enableStdout","--nes.autoConfigureInput=false","--nes.port1.type=NesController",
                "--debug.scriptWindow.allowIoOsAccess=true","--preferences.overrideSaveDataFolder=true",
                "--preferences.saveDataFolder="+folder],cwd=work,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",
                DOTNET_ROOT_X64="C:/works/dotnet"),creationflags=subprocess.CREATE_NO_WINDOW,timeout=180,
                stdout=log,stderr=subprocess.STDOUT,check=True)
        tape=(work/"chapter.chr").read_text()
        (OUT/f"{name}.chr").write_text(tape)
        frame=0
        coverage={}
        for line in tape.splitlines():
            k,a,v=(int(n,16) for n in line.split())
            if k==3:
                frame=a
                coverage[frame]=Counter()
            if k==2:
                coverage[frame]["ram" if v>>12==0x23b else "upper" if v>=0x220000 else "lower"]+=1
        (OUT/f"{name}.tsv").write_bytes((work/"mesen-fields.tsv").read_bytes())
        (OUT/f"{name}.ppm").write_bytes((work/"ref-60.ppm").read_bytes())
        print(name,coverage)
        assert len(coverage)==3 and all(sum(row.values())>1000 for row in coverage.values())
        return coverage


def sxrom():
    # Every completed serial register, including changes between frame-end samples.
    raw=(OUT.parent/"nes-surom1085/ff2.trace").read_text().splitlines()
    assert raw[-1]=="END 3600"
    counters=[Counter() for _ in range(4)]
    n=bits=writes=resets=0
    for line in raw[:-1]:
        k,a,v,_=(int(s,16) for s in line.split())
        if k or a<0x8000:
            continue
        writes+=1
        if v&128:
            bits=n=0
            resets+=1
            continue
        bits|=(v&1)<<n
        n+=1
        if n==5:
            counters[(a>>13)&3][bits]+=1
            n=bits=0
    assert all(counters) and all(not (v&2) for c in counters[1:3] for v in c)
    return dict(frames=3600,raw_writes=writes,serial_resets=resets,registers=counters,
                note="Decoded write stream, not proof of an 8 KiB board. CHR A13 not set by these serial words.")


if __name__=="__main__":
    results={"ff2":sxrom()}
    for path in (Path.home()/"Downloads/test").glob("Fire Emblem*.nes"):
        name=CASES.get(crc32(path.read_bytes()))
        if name:
            results[name]=trace(path,name)
            results[name+"-play"]=trace(path,name+"-play",chapter=True)
    assert len(results)==5
    (OUT/"reference.json").write_text(json.dumps(results,indent=2)+"\n")
