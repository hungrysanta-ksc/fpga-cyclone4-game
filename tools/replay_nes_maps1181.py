# SPDX-License-Identifier: MIT
"""Map-only continuous 65816 replay; timing of the full path is measured separately."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import measure_nes_port1165 as snes
from nes_span1181 import emit, prepare

LUA = Path(__file__).resolve().parents[1] / "tests/nes-functional/maps1181.lua"


def encode(old, new, g, bank):
    words = struct.unpack("<768H", new)
    previous = struct.unpack("<768H", old)
    tags, values = [], []
    i = 0
    while i < len(words):
        first = i
        while i < len(words) and words[i] != previous[i]:
            i += 1
        if i == first:
            i += 1
            continue
        tags.append((i-first)*1024+first)
        values.extend(words[first:i])
    if not tags or len(tags)>24 or len(values)>38:
        return b"", b"", []
    header = [37, g-2, g, bank*32768+len(tags)]
    data = struct.pack("<"+"H"*(4+len(tags)+len(values)), *header, *tags, *values)
    reference = struct.pack("<4H", *header) + snes.independent_reference(old, new)[8:]
    assert data == reference
    return data, reference, [tag//1024 for tag in tags]


def vectors(inputs, dest, rtl, allow_empty=False):
    pages = [(inputs/f"frame{g}.metadata").read_bytes()[:4096] for g in range(905,976)]
    stats = []
    with dest.open("wb") as f:
        f.write(pages[0]+pages[1])
        for i,new in enumerate(pages[2:]):
            g = 907+i
            old = pages[i]
            areas = [encode(old[o:o+1536],new[o:o+1536],g,g%2) for o in (0,2048)]
            reason = "sparse"
            if any(old[o:o+512]!=new[o:o+512] for o in (1536,3584)):
                reason = "outside"
            elif any(not data for data,_,_ in areas):
                reason = "overflow" if any(not data and old[o:o+1536]!=new[o:o+1536]
                          for o,(data,_,_) in zip((0,2048),areas)) else "empty"
            scans=[rtl[i],rtl[i+69]]
            assert all(scan["g"]==g for scan in scans)
            f.write(struct.pack("<H",sum(scan["cycles"] for scan in scans)+scans[0]["tail_cycles"]))
            assert bool(scans[0]["tail_equal"] and all(scan["payload"] for scan in scans)) == (reason=="sparse" or (allow_empty and reason=="empty"))
            f.write(bytes([scans[0]["tail_equal"],*(len(bytes.fromhex(scan["payload"]))//2 for scan in scans)]))
            for (data,ref,_),scan in zip(areas,scans):
                payload=bytes.fromhex(scan["payload"])
                if allow_empty and not data and len(payload)==16:
                    header=struct.pack("<4H",37,g-2,g,(g%2)*32768)
                    assert payload==header*2
                else:
                    assert payload==data+ref
                f.write(payload)
            f.write(new)
            stats.append(dict(g=g,route=reason,lengths=[r[2] for r in areas]))
    return stats


def image(cut, allow_empty=False, fixed_control=False, board_window=False, side_dma=False, live_map=False):
    c=snes.Code(0x8000)
    m=c.absolute
    def wait(label):
        for phase,branch in (("active",0x30),("blank",0x10)):
            k=label+phase
            c.label(k)
            m(0xad,0x4212)
            c.branch(branch,k)
    def require(op,label):
        c.branch(op,label)
        c.jump("reject")
        c.label(label)
    def word(reg,val):
        m(0xa9,val)
        m(0x8d,reg)
    c.emit(0x78,0x18,0xfb,0xc2,0x30)
    m(0xa2,0x1fff)
    c.emit(0x9a)
    m(0xa9,0)
    c.emit(0x5b,0xe2,0x20)
    c.store(0x4200,0)
    c.store(0x4201,0x80)
    c.store(0x2115,0x80)
    c.store(0x2100,15)
    c.store(0x4304,0x7e)
    c.emit(0xc2,0x20)
    word(0x4300,0x1801)
    c.emit(0xe2,0x20)
    if allow_empty:
        # Cold fixture has already published 905 and 906. Thereafter only the
        # final ACK path may validate a bank; every attempted update revokes it.
        c.emit(0xc2,0x20)
        word(0x52,906)
        word(0x54,905)
        c.emit(0xe2,0x20)
    if live_map:
        import receiver_nes1184 as receiver
        receiver.seed(c)
    c.label("frame")
    c.emit(0xea)
    c.label("ready")
    m(0xad,0x213f)
    m(0xad,0x2137)
    m(0xad,0x213d)
    c.emit(0xc5,0x4e)
    c.branch(0xd0,"ready")
    m(0xad,0x6068)
    if live_map:
        receiver.call(c)
    c.label("export")
    m(0xad,0x6069)
    c.branch(0xf0,"export")
    c.emit(0xa5,0x49)
    require(0xd0,"inside")
    for j in (0,1):
        c.emit(0xa5,0x40+2*j)
        require(0xd0,f"region{j}")
    if allow_empty:
        # Both regions must have a scanner receipt, one or both with data.
        c.emit(0xa5,0x40,0x05,0x42,0xc9,8)
        require(0xd0,"has_changes")
        c.emit(0xc2,0x20,0xa5,0x48)
        m(0x29,1)
        c.emit(0x0a,0xaa,0x86,0x4f)
        m(0xbd,0x52)
        c.emit(0xc5,0x44)
        require(0xf0,"resident")
        c.emit(0xe2,0x20)
    # Copy both scanner directions through the B-bus WRAM port before receipt.
    c.emit(0xc2,0x20)
    word(0x4300,0x8000)
    c.emit(0xe2,0x20)
    c.store(0x4304,0x40)
    c.store(0x2183,0)
    for j,h in enumerate((0x0800,0x0b00)):
        for n in (0,1):
            c.emit(0xc2,0x20)
            word(0x4302,0x800+j*512+n*256)
            word(0x2181,h+n*256)
            c.emit(0xa5,0x40+2*j)
            m(0x8d,0x4305)
            c.emit(0xe2,0x20)
            c.store(0x420b,1)
    c.emit(0xc2,0x20)
    word(0x4300,0x1801)
    c.emit(0xe2,0x20)
    c.store(0x4304,0x7e)
    for j,h in enumerate((0x0800,0x0b00)):
        c.emit(0xc2,0x20,0xa6,0x40+2*j)
        c.label("compare"+str(j))
        m(0xbd,h-2)
        m(0xdd,h+0x100-2)
        require(0xf0,"equal"+str(j))
        c.emit(0xca,0xca)
        c.branch(0xd0,"compare"+str(j))
        for k,addr in enumerate((0x44,0x46)):
            m(0xad,h+2+k*2)
            c.emit(0xc5,addr)
            require(0xf0,f"id{j}{k}")
        m(0xad,h)
        m(0xc9,37)
        require(0xf0,f"epoch{j}")
        m(0xad,h+6)
        m(0x29,0x8000)
        c.emit(0xc5,0x4a)
        require(0xf0,f"bank{j}")
    c.emit(0xe2,0x20)
    if board_window:
        from nes_verify1183 import transfer
        transfer(c, prior=False, live_map=live_map)
    c.store(0x606a,1)
    if board_window:
        transfer(c, prior=True, live_map=live_map)
    if allow_empty:
        c.emit(0xc2,0x20)
        m(0xa9,0xffff)
        c.emit(0xa6,0x4f)  # X selects the acknowledged generation of this target bank.
        m(0x9d,0x52)
        c.emit(0xe2,0x20)
    wait("sparse")
    if allow_empty:
        from nes_empty1182 import readback
        readback(c)
    c.emit(0xa5,0x48)
    c.branch(0xf0,"even")
    c.jump("odd")
    c.label("even")
    for name,base in (("even",0x4000),("odd",0x6000)):
        if name=="odd":
            c.label(name)
        for j,h in enumerate((0x0800,0x0b00)):
            prefix=f"{name}{j}"
            if allow_empty:
                c.emit(0xa5,0x40+j*2,0xc9,8)
                c.branch(0xd0,prefix+"_nonempty")
                c.jump(prefix+"_done")
                c.label(prefix+"_nonempty")
            if fixed_control and j==1:
                from nes_empty1182 import fixed_right
                fixed_right(c,h,base+1024,prefix,require)
            prepare(c,h,prefix)
            emit(c,h,base+1024*j,prefix,cut)
            if allow_empty or (fixed_control and j==1):
                c.label(prefix+"_done")
        c.jump("publish")
    c.label("reject")
    c.emit(0xe2,0x20)
    if allow_empty:
        c.emit(0xc2,0x20,0xa5,0x48)
        m(0x29,1)
        c.emit(0x0a,0xaa,0x86,0x4f)
        m(0xa9,0xffff)
        m(0x9d,0x52)
        c.emit(0xe2,0x20)
    c.store(0x606b,1)
    # Full replacement validates all words and overwrites both 2 KiB halves.
    c.emit(0xc2,0x20)
    m(0xa2,4094)
    c.label("fullcheck")
    if live_map:
        c.emit(0x8a,0x18,0x65,0x60,0xa8,0xda,0xbb,0xbf,0,0,0x7f,0xfa,0xdf,0,0x50,0x7e)
    else:
        c.emit(0xbf,0,0x40,0x7e,0xdf,0,0x50,0x7e)
    c.branch(0xd0,"failed")
    c.emit(0xca,0xca)
    c.branch(0x10,"fullcheck")
    c.emit(0xe2,0x20)
    c.jump("full")
    c.label("failed")
    c.emit(0xdb)
    c.label("full")
    for j in (0,1):
        wait("full"+str(j))
        m(0xad,0x6060)
        c.emit(0xc9,1)
        require(0xf0,f"full_live{j}")
        c.emit(0xc2,0x20,0xa5,0x4c)
        if j:
            c.emit(0x18)
            m(0x69,1024)
        m(0x8d,0x2116)
        if live_map:
            c.emit(0xa5,0x60,0x18)
            m(0x69,2048*j);m(0x8d,0x4302)
        else:
            word(0x4302,0x4000+2048*j)
        word(0x4305,2048)
        c.emit(0xe2,0x20)
        if live_map:
            c.store(0x4304,0x7f)
        c.store(0x420b,1)
    c.label("publish")
    if side_dma:
        c.emit(0x22, 0x00, 0x28, 0x7e)
        c.label("side_complete")
    m(0xad,0x6060)
    c.emit(0xc9,1)
    require(0xf0,"current")
    if fixed_control:
        # Leave headroom for the live poll and the actual BG1SC write.
        m(0xad,0x213f)
        m(0xad,0x2137)
        m(0xad,0x213d)
        c.emit(0x85,0x56)
        m(0xad,0x213d)
        c.emit(0x29,1)
        c.branch(0xd0,"late_publish")
        c.emit(0xa5,0x56,0xc9,246)
        c.branch(0xb0,"late_publish")
        c.emit(0xc9,225)
        c.branch(0xb0,"inside_blank")
        c.label("late_publish")
        wait("retry_publish")
        c.jump("side_complete" if side_dma else "publish")
        c.label("inside_blank")
    c.emit(0xa5,0x4d)
    m(0x8d,0x2107)
    if live_map:
        receiver.call(c,final=True);receiver.call(c,confirm=True)
    c.store(0x6062,1)
    if allow_empty:
        c.emit(0xc2,0x20,0xa6,0x4f,0xa5,0x46)
        m(0x9d,0x52)
        c.emit(0xe2,0x20)
    if live_map:
        receiver.rotate(c)
    c.jump("frame")
    code=c.finish()
    binary=snes.rom(True)[0]
    binary[:len(code)]=code
    if live_map:
        routine=receiver.receive()
        assert len(code)<0x3800
        binary[0x3800:0x3800+len(routine)]=routine
    return binary,c.labels["frame"]


def run(a):
    a.out.mkdir()
    shapes=vectors(a.inputs,a.out/"pages.bin",json.loads(a.rtl.read_bytes()))
    rows={}
    for cut,faults in [(n,False) for n in a.cuts]+[(2,True)]:
        binary,entry=image(cut)
        for lead in (6,24):
            key=f"cut{cut}_{lead}"+("_faults" if faults else "")
            with tempfile.TemporaryDirectory(prefix="map1181-") as tmp:
                wd=Path(tmp)
                shutil.copyfile(a.out/"pages.bin",wd/"pages.bin")
                (wd/"maps.sfc").write_bytes(binary)
                (wd/"maps.lua").write_text(f"local BASE={json.dumps(wd.as_posix()+'/')}\nlocal ENTRY={entry}\nlocal LEAD={lead}\nlocal FAULTS={str(faults).lower()}\n"+LUA.read_text(),encoding="utf8")
                cmd=[str(a.mesen),"--testRunner",str(wd/"maps.lua"),str(wd/"maps.sfc"),"--timeout=60",
                     "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                     "--debug.scriptWindow.allowIoOsAccess=true"]
                with (a.out/(key+".log")).open("wb") as fp:
                    proc=subprocess.run(cmd,cwd=wd,stdout=fp,stderr=subprocess.STDOUT,timeout=85,
                        creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                if (wd/"error").exists():
                    raise ValueError((wd/"error").read_text())
                if (wd/"events").exists():
                    shutil.copyfile(wd/"events",a.out/(key+".events"))
                assert proc.returncode==0,key
                records=[list(map(int,r.split())) for r in (wd/"events").read_text().splitlines()]
                assert len(records)==69
                rows[key]=records
                print(key,records[-1],flush=True)
    (a.out/"series.json").write_text(json.dumps(dict(shapes=shapes,rows=rows))+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","inputs","mesen","rtl"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--cuts",nargs="+",type=int,choices=(2,3,4,5,39),default=(39,5,4,3,2))
    run(p.parse_args())
