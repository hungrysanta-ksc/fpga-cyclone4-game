# SPDX-License-Identifier: MIT
"""Capture canonical map writes from the native planner consuming real collector packets."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from measure_nes_aperture1164 import ROOT, sha
from run_nes_geometry230 import ROM_SHA


def capture(out, rom):
    rom=rom.resolve()
    assert sha(rom)==ROM_SHA
    src=ROOT.parent/"probes/nes-delta231/test07"
    wires=ROOT.parent/"probes/nes-geometry230/rtl02"
    gcc=Path("C:/altera_standard/25.1std/questa_fse/gcc-7.4.0-mingw64vc16/bin/gcc.exe")
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="collector1184-") as tmp:
        wd=Path(tmp)
        for glob in ("*.c","*.inc","*.h","palette.bin"):
            for p in src.glob(glob):
                shutil.copyfile(p,wd/p.name)
        host=wd/"host.c"
        s=host.read_text()
        anchor="assert(cache.prepared);verify_bank();cost225();"
        assert s.count(anchor)==1
        # Record this while the generation is still prepared and uncommitted.
        s=s.replace(anchor,'''assert(cache.prepared);
 FILE *live=fopen("source.bin","ab");assert(live);
 assert(fwrite(&candidate.map_dirty,8,1,live)==1);
 assert(fwrite(candidate.map,1,4096,live)==4096);fclose(live);
 verify_bank();cost225();''')
        host.write_text(s)
        env=dict(os.environ,PATH=str(gcc.parent)+os.pathsep+os.environ["PATH"])
        subprocess.run([gcc,"-std=c11","-O2",*[p.name for p in wd.glob("*.c")],"-o","host.exe"],
                       cwd=wd,check=True,env=env)
        with (out/"producer.log").open("wb") as f:
            subprocess.run([wd/"host.exe",wires,rom,"905","975",src],cwd=wd,check=True,env=env,stdout=f)
        raw=(wd/"source.bin").read_bytes()
    assert len(raw)==71*4104
    packets=bytearray()
    masks=[]
    for i in range(71):
        dirty,=struct.unpack_from("<Q",raw,i*4104)
        page=raw[i*4104+8:(i+1)*4104]
        assert page==(src/f"frame{905+i}.metadata").read_bytes()[:4096]
        masks.append(dirty)
        mask=(1<<64)-1 if i<3 else masks[-1]|masks[-2]|masks[-3]
        ranges=[]
        for j in range(64):
            if (mask>>j)&1:
                if ranges and sum(ranges[-1])==j and ranges[-1][1]<3:
                    ranges[-1][1]+=1
                else:
                    ranges.append([j,1])
        packets+=struct.pack("<H",len(ranges))
        for j,n in ranges:
            packets+=struct.pack("<HH",64*j,64*n)+page[64*j:64*(j+n)]
    (out/"pages.bin").write_bytes(packets)
    (out/"cold.bin").write_bytes(b"".join(raw[i*4104+8:(i+1)*4104] for i in range(71)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","rom"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    capture(a.out,a.rom)
