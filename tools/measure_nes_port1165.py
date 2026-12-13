# SPDX-License-Identifier: MIT
"""Replay four FPGA windows on one SNES bus, with real 65816 token writes."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from measure_nes_aperture1164 import (ROOT, HOST_HZ, MASTER_HZ, RELEASE_CLOCKS, cold_restore,
                                      independent_reference, sha, run_process, MODULES, PRODUCER, BENCH, share)
from measure_nes_sparse1163 import (Code, BANK, EPOCH, PREVIOUS, FIXTURE_GENERATION, FIXTURE_OFFSET,
                                   FRAME_CLOCKS, MAP_BYTES, TARGET_WORD, WRAM, spans)

# This pilot fixes the descriptor schedule, never the changed words or their addresses.
CHUNKS = [(0,16,0), (0,48,132*16), (0,264,0), (1,288,85*32)]
TARGETS = (0x1000,0x1010,0x1080)
PRIOR_CHUNKS = CHUNKS[:2]+[(0,80,0)]+[(1,32,s*32) for s in (72,74,76,78)]+[(1,128,81*32)]
PRIOR_TARGETS = (0x1000,0x1010,0x1080,0x10a0,0x10c0,0x10e0,0x1110)


def emit_span1180(c, header, target, runs, prefix, live, require):
    mem = c.absolute
    # Four dynamic descriptors, no embedded offsets, lengths or payload.
    # Compare the length while A still holds the offset. AND, ORA and
    # STA preserve carry, so the 2/3 split needs no WRAM reload.
    c.label(prefix+"batch1180")
    for lane in range(4):
        def mark(k):
            return f"{prefix}{k}_at_{lane}"
        c.label(mark("span"))
        live(mark("span_live"))
        c.emit(0xc2,0x20)
        mem(0xbd,header+8+lane*2)
        c.label(mark("length_test"))
        mem(0xc9,0x0800)
        c.branch(0x90,mark("single"))
        mem(0xc9,0x1000)
        require(0x90,mark("valid"))
        mem(0xc9,0x0c00)
        c.label(mark("wide"))
        mem(0x29,1023)
        mem(0x09,target)
        mem(0x8d,0x2116)
        c.branch(0x90,mark("two"))
        for name in ("third","two"):
            c.label(mark(name))
            mem(0xb9,0)
            mem(0x8d,0x2118)
            c.emit(0xc8,0xc8)
        c.label(mark("skip"))
        c.branch(0x80,mark("one"))
        # The single-word length bit is also the right page bit.
        c.label(mark("single"))
        mem(0x09,target)
        mem(0x8d,0x2116)
        c.label(mark("one"))
        mem(0xb9,0)
        mem(0x8d,0x2118)
        c.emit(0xc8,0xc8)
        c.label(mark("advance"))
        if lane==3:
            c.emit(0x8a,0x18)  # TXA, CLC
            mem(0x69,8)
            c.emit(0xaa)       # TAX
        c.emit(0xe2,0x20)
    mem(0xe0,runs*2)
    c.branch(0xf0,prefix+"span_end")
    c.jump(prefix+"batch1180")


def rom(port, poll_map=False, *, prior=False, linked=False, side=None, gate_seal=False, span1180=False, dma_cut=None):
    chunks,targets=(PRIOR_CHUNKS,PRIOR_TARGETS) if prior else (CHUNKS,TARGETS)
    gen=FIXTURE_GENERATION-int(prior)
    first_token=1701-len(chunks) if prior else 1701
    runs=8 if prior else 24
    half=chunks[2][1]//2
    base=0x40 if prior else 0x60
    tag=0x16 if linked and not prior else 0x10
    c = Code(0x9000 if linked and not prior else 0x8000)
    mem = c.absolute

    def word(address, value):
        mem(0xa9, value)
        mem(0x8d, address)

    def require(branch, label):
        c.branch(branch, label)
        c.jump("reject")
        c.label(label)

    def live(label):
        # Diagnostic sideband distinct from the real $6040 descriptor and consume interface.
        mem(0xad, 0x6060)
        c.emit(0xc9, 1)
        require(0xf0, label)

    def descriptor(i):
        kind, size, offset = chunks[i]
        c.emit(0xc2, 0x20)
        for j, value in enumerate([1 | kind<<8, size, offset, gen, first_token+i, 0]):
            mem(0xad, 0x6040+j*2)
            mem(0xc9, value)
            require(0xf0, f"desc_{i}_{j}")

    def retire(i):
        live(f"release_{i}")
        c.emit(0xc2, 0x20)
        word(0x604c, first_token+i)
        word(0x604e, 0)
        c.emit(0xe2, 0x20)
        c.store(0x6050, 0xa5)

    def guard_line(limit, label):
        mem(0xad, 0x213f)
        mem(0xad, 0x2137)
        mem(0xad, 0x213d)
        c.emit(0x85, 0x1c)
        mem(0xad, 0x213d)
        c.emit(0x29, 1)
        c.branch(0xd0, label)
        c.emit(0xa5, 0x1c, 0xc9, limit+1)
        c.branch(0xb0, label)

    if linked and not prior:
        c.jump("resume")
    c.emit(0x78,0x18,0xfb,0xc2,0x30)
    mem(0xa2, 0x1fff)
    c.emit(0x9a)
    mem(0xa9, 0)
    c.emit(0x5b,0xe2,0x20)
    for register,value in ((0x4200,0),(0x4201,0x80),(0x420c,0),(0x2100,15),
                           (0x2115,0x80),(0x2107,base^0x20)):
        c.store(register,value)
    for suffix,op in (("active",0x30),("blank",0x10)):
        c.label(suffix)
        mem(0xad,0x4212)
        c.branch(op,suffix)
    c.label("reference")
    c.emit(0xea)
    c.label("resume")
    if side:
        # Hidden staging for this generation only, before capture approval.
        addr=0x1200 if prior else 0x1500
        c.label("side_wait")
        mem(0xad,0x6064)
        c.branch(0xf0,"side_wait")
        c.emit(0xc2,0x20)
        for reg,value in ((0x4300,0x8000),(0x4302,0x1800),(0x4305,len(side)),(0x2181,addr)):
            word(reg,value)
        c.emit(0xe2,0x20)
        c.store(0x4304,0x40)
        c.store(0x2183,0)
        c.store(0x420b,1)
        # Diagnostic expected bytes are assembled from independent metadata.
        # No publication is permitted on an incomplete or corrupt side copy.
        c.emit(0xc2,0x20)
        for k in range(0,len(side)-1,2):
            mem(0xad,addr+k)
            mem(0xc9,int.from_bytes(side[k:k+2],"little"))
            require(0xf0,f"side_{k}")
        c.emit(0xe2,0x20)
        mem(0xad,addr+len(side)-1)
        c.emit(0xc9,side[-1])
        require(0xf0,"side_done")
        hd=0x4320 if prior else 0x4330
        # Preconfigure the changed OAM prefix and the next HDMA table.
        c.emit(0xc2,0x20)
        for reg,value in ((0x4310,0x0400),(0x4312,addr),(0x4315,112),
                          (hd,0x0d03),(hd+2,addr+116)):
            word(reg,value)
        c.emit(0xe2,0x20)
        c.store(0x4314,0x7e)
        c.store(hd+4,0x7e)
        c.label("side_checked")
    c.label("wait")
    mem(0xad,0x6060)
    c.branch(0xf0,"wait")
    c.emit(0xc2,0x20)
    for address,value in ((tag,gen-2),(tag+2,EPOCH),(tag+4,gen&1)):
        mem(0xad,address)
        mem(0xc9,value)
        require(0xf0,f"base_{address}")
    word(0x4300,0x8000)
    c.emit(0xe2,0x20)
    c.store(0x4304,0x40)
    c.store(0x2183,0)
    for i,dest in enumerate((0x1000,0x1010,WRAM)):
        if i==2 and poll_map:
            c.label("map_wait")
            live("receiving")
            mem(0xad,0x6040)
            c.branch(0xf0,"map_wait")
        descriptor(i)
        word(0x2181,dest)
        word(0x4302,0x0800)
        word(0x4305,chunks[i][1])
        c.emit(0xe2,0x20)
        c.store(0x420b,1)
        c.emit(0xea)
        if i<2:
            retire(i)

    c.label("verify")
    for start in range(0,half,20):
        c.emit(0xc2,0x20)
        for offset in range(start,min(half,start+20),2):
            mem(0xad,WRAM+offset)
            mem(0xcd,WRAM+half+offset)
            c.branch(0xd0,f"bad_{start}")
        c.branch(0x80,f"verified_{start}")
        c.label(f"bad_{start}")
        c.jump("reject")
        c.label(f"verified_{start}")
        c.emit(0xe2,0x20)
        live(f"live_{start}")
    if gate_seal:
        c.label("capture_gate")
        live("gate_ok")
        mem(0xad,0x6066)
        c.branch(0xf0,"capture_gate")
        c.emit(0xc9,1)
        require(0xf0,"capture_valid")
    retire(2)
    if dma_cut is not None:
        from nes_span1181 import prepare
        c.emit(0xc2,0x20)
        word(0x4300,0x1801)
        c.emit(0xe2,0x20)
        c.store(0x4304,0x7e)
        prepare(c,WRAM,"hybrid")
    mem(0xad,0x4212)
    c.branch(0x10,"blank_wait")
    # Admission is identical for both variants. Keep the final publication guard.
    guard_line(230,"next")
    c.branch(0x80,"upload")
    c.label("next")
    live("next_ok")
    mem(0xad,0x4212)
    c.branch(0x30,"next")
    c.label("blank_wait")
    live("blank_ok")
    mem(0xad,0x4212)
    c.branch(0x10,"blank_wait")

    c.label("upload")
    c.emit(0xc2,0x20)
    mem(0x9c,tag)
    if dma_cut is None:
        word(0x4300,0x1801)
        c.emit(0xe2,0x20)
        c.store(0x4304,0x7e)
        mem(0xa2,0)
        mem(0xa0,WRAM+8+runs*2)
    if dma_cut is not None:
        from nes_span1181 import emit
        emit(c,WRAM,base*256+FIXTURE_OFFSET//2,"hybrid",dma_cut)
    elif span1180:
        assert port and runs%4==0 and FIXTURE_OFFSET//2==0x0400
        emit_span1180(c, WRAM, base*256+FIXTURE_OFFSET//2, runs, "", live, require)
    else:
        c.label("span")
        live("span_live")
        c.emit(0xc2,0x20)
        mem(0xbd,WRAM+8)
        mem(0x29,1023)
        assert TARGET_WORD & 1023 == 0
        mem(0x09,base*256+FIXTURE_OFFSET//2)
        mem(0x8d,0x2116)
        c.label("length_test")
        mem(0xbd,WRAM+8)
        if port:
            # X indexes descriptors. Y advances through the packed data only.
            # The fixed pilot admits only runs of 1..3 words, checked against the oracle.
            mem(0xc9,0x0800)
            c.branch(0x90,"one")
            mem(0xc9,0x0c00)
            c.branch(0x90,"two")
            mem(0xc9,0x1000)
            require(0x90,"three")
            for name in ("third","two","one"):
                c.label(name)
                mem(0xb9,0)
                mem(0x8d,0x2118)
                c.emit(0xc8,0xc8)
            c.label("advance")
            c.emit(0xe2,0x20)
        else:
            # Same two cursors as the port path, with the DMA source auto-increment.
            c.emit(0xeb,0x4a)
            mem(0x29,0x7e)
            mem(0x8d,0x4305)
            mem(0x8c,0x4302)
            c.emit(0xe2,0x20)
            c.store(0x420b,1)
            mem(0xac,0x4302)
        c.emit(0xe8,0xe8)
        mem(0xe0,runs*2)
        c.branch(0xd0,"span")
    c.label("span_end")
    mem(0xc0,WRAM+half)
    require(0xf0,"length_ok")
    for i,source in enumerate((0x1000,0x1010)+(0x0800,)*(len(chunks)-3)):
        live(f"tiles_{i}")
        if i>=2:
            descriptor(i+1)
            c.emit(0xe2,0x20)
            c.store(0x4304,0x40)
        c.emit(0xc2,0x20)
        word(0x2116,targets[i])
        word(0x4302,source)
        word(0x4305,chunks[i+(i>=2)][1])
        c.emit(0xe2,0x20)
        c.store(0x420b,1)
        c.emit(0xea)
        if i>=2:retire(i+1)
    mem(0xad,0x4212)
    require(0x30,"still_blank")
    if side:
        # Test the line before touching the visible OAM.
        guard_line(245,"reject")
        live("side_live")
        c.store(0x2102,0)
        c.store(0x2103,0)
        c.store(0x420b,2)
        c.store(0x420c,4 if prior else 8)
    guard_line(246,"reject")
    live("before_show")
    c.store(0x2107,base)
    c.emit(0xc2,0x20)
    word(tag,gen)
    c.emit(0xe2,0x20)
    c.store(0x6062,1)
    if linked and prior:
        mem(0x4c,0x9000)
    else:
        c.jump("done")
    c.label("reject")
    c.emit(0xc2,0x20)
    mem(0x9c,tag)
    c.emit(0xe2,0x20)
    c.store(0x6062,0)
    c.label("done")
    c.branch(0x80,"done")
    program = c.finish()
    image = bytearray([255])*32768
    image[:len(program)] = program
    image[0x7fc0:0x7fd5] = b"NES1165 SHARED PORT".ljust(21)
    image[0x7fd5:0x7fdc] = bytes((0x20,0,5,0,1,0,0))
    for offset in range(0x7fe0,0x8000,2):
        struct.pack_into("<H",image,offset,0x8000)
    return image,len(program),c.labels

LUA = r"""
local ref,offer,shown,line,verify,opened,first,last=nil,nil,nil,-1,nil,0,nil,nil
local dmas,events,releases={}, {}, {}
local idx,at,cmd,desc=1,0,0,0
local function now() return emu.getState().masterClock end
local function tick() return now()-ref-PERIOD+LEAD end
local function bind(typ,a,b,func)
    emu.addMemoryCallback(function(...)
        local ok,v=pcall(func,...)
        if ok then return v end
        local f=assert(io.open(BASE.."fail.txt","w"))
        f:write(tostring(v));f:close()
        emu.stop(1)
    end,typ,a,b)
end
local function hex(s,off) return tonumber(s:sub(1+off*2,2+off*2),16) end
local function rec(a,v,wr)
    events[#events+1]=string.format("%d %x %x %d",tick(),a,v,wr)
    return v
end
local function w(addr,v)
    emu.write(addr,v&255,emu.memType.snesWorkRam)
    emu.write(addr+1,v>>8,emu.memType.snesWorkRam)
end
local function vr(a) return emu.read(a,emu.memType.snesVideoRam) end
local rd,wr,exec=emu.callbackType.read,emu.callbackType.write,emu.callbackType.exec
bind(exec,REF_PC,REF_PC,function()
    ref=now()
    for i=0,1535 do
        emu.write(HIDDEN+i,hex(OLD,i),emu.memType.snesVideoRam)
        emu.write(FRONT+i,57,emu.memType.snesVideoRam)
    end
    w(16,FAULT=="base" and GEN-3 or GEN-2);w(18,37);w(20,GEN&1)
end)
bind(rd,0x6060,0x6060,function()
    if not ref or tick()<50 then return 0 end
    if not offer then offer=tick() end
    if (FAULT=="stop_check" and verify and tick()-verify>500)
       or (FAULT=="stop_upload" and opened==1)
       or (FAULT=="stop_tile" and opened==27)
       or (FAULT=="stop_show" and idx==5) then return 0 end
    return 1
end)
bind(exec,VERIFY_PC,VERIFY_PC,function() verify=tick() end)
bind(rd,0x6040,0x604b,function(a)
    if idx==3 and MAP_AT>0 then
        assert(a==0x6040 and desc==0)
        local v=tick()>=MAP_AT and 1 or 0
        if v==1 then MAP_AT=0 end
        return rec(a,v,0)
    end
    assert(a==0x6040+desc and idx<=COUNT,"descriptor order")
    local v=hex(HEADS[idx],desc)
    desc=desc+1
    return rec(a,v,0)
end)
bind(rd,0x400800,0x400fff,function(a)
    assert(desc==12 and a==0x400800+at and at<#DATA[idx]//2,"aperture order")
    local v=hex(DATA[idx],at)
    at=at+1
    return rec(a,v,0)
end)
bind(wr,0x604c,0x6050,function(a,v)
    assert(a==0x604c+cmd and at==#DATA[idx]//2,"incomplete receipt")
    assert(v==(cmd==4 and 165 or hex(HEADS[idx],8+cmd)),"token mismatch")
    rec(a,v,1)
    cmd=cmd+1
    if cmd==5 then
        releases[idx]=tick()
        idx=idx+1;at=0;cmd=0;desc=0
    end
end)
bind(wr,0x2116,0x2116,function()
    opened=opened+1
    if opened==1 then first=tick() end
    if opened==NR+1 then last=tick() end
end)
bind(wr,0x420b,0x420b,function() dmas[#dmas+1]=tick() end)
bind(wr,0x2107,0x2107,function(_,v)
    if v==DISPLAY then
        shown=tick()
        line=emu.getState()["ppu.scanline"]
        assert(line>=225 and line<=246,"late publish "..line)
    end
end)
bind(wr,0x6062,0x6062,function(_,v)
    local normal=FAULT=="normal"
    assert((v==1)==normal and (shown~=nil)==normal,"unexpected ACK "..v.." spans "..opened.." tick "..tick())
    local kept=emu.read(16,emu.memType.snesWorkRam)+256*emu.read(17,emu.memType.snesWorkRam)
    assert(kept==(normal and GEN or 0),"retained generation")
    if normal then
        assert(idx==COUNT+1 and opened==NR+COUNT-1 and #dmas==(PORT and COUNT+2 or COUNT+2+NR),"traffic")
        for j=1,COUNT-1 do
            local q=j<3 and j or j+1
            for k=0,#DATA[q]//2-1 do assert(vr(ADDR[j]*2+k)==hex(DATA[q],k),"tile data") end
        end
    elseif FAULT=="stop_upload" then assert(opened==1 and idx==4,"stop_upload")
    elseif FAULT=="stop_tile" then assert(opened==27 and idx==4,"stop_tile")
    elseif FAULT=="stop_show" then assert(opened==27 and idx==5,"stop_show")
    else assert(opened==0 and idx<=3,"premature writes") end
    local dirty={}
    for i=0,1535 do
        local updated=opened>=NR or (opened==1 and i>=LEFT and i<RIGHT)
        local actual=vr(HIDDEN+i)
        assert(actual==hex(updated and NEW or OLD,i),"map mismatch "..i)
        assert(vr(FRONT+i)==57,"front map changed")
        dirty[#dirty+1]=string.char(actual)
    end
    local function save(path,data)
        local f=assert(io.open(BASE..path,"wb"))
        f:write(data);f:close()
    end
    save("hidden.bin",table.concat(dirty))
    save("access.txt",table.concat(events,"\n").."\n")
    save("timing.txt",table.concat({offer,verify or -1,releases[1] or -1,releases[2] or -1,
        releases[3] or -1,first or -1,last or -1,releases[4] or -1,shown or -1,line,tick(),#dmas,opened},","))
    emu.stop(0)
end)
"""


def run(a,out,lead,port,frame,data,heads,fault="normal",*,map_at=0,prefix=0,prior=False):
    folder=out/f"{'port' if port else 'dma'}-{lead}-{fault}"
    folder.mkdir()
    image,size,labels=rom(port,map_at>0,prior=prior)
    data,heads=list(data),list(heads)
    if fault in ("reference","data","identity","address","overlap"):
        corrupt=bytearray(data[2])
        if fault=="overlap":
            corrupt[10:12]=corrupt[8:10]
        else:
            corrupt[dict(reference=len(corrupt)-1,data=len(corrupt)//2-1,identity=4,address=8)[fault]]^=1
        data[2]=bytes(corrupt)
    if fault in ("token","partial"):
        corrupt=bytearray(heads[2])
        corrupt[8 if fault=="token" else 2]^=1
        heads[2]=bytes(corrupt)
    def array(seq):
        return "{"+",".join(json.dumps(x.hex()) for x in seq)+"}"
    left,right=spans(*frame,0)[0]
    const=dict(HEADS=array(heads),DATA=array(data),OLD=json.dumps(frame[0].hex()),NEW=json.dumps(frame[1].hex()),
               FAULT=json.dumps(fault),LEAD=lead*1364-prefix,MAP_AT=map_at,PERIOD=FRAME_CLOCKS,LEFT=left,RIGHT=right,
               REF_PC=labels["reference"],VERIFY_PC=labels["verify"],PORT=json.dumps(port),
               ADDR="{"+",".join(map(str,PRIOR_TARGETS if prior else TARGETS))+"}",
               GEN=956 if prior else 957,FRONT=0xc800 if prior else 0x8800,
               HIDDEN=0x8800 if prior else 0xc800,NR=8 if prior else 24,
               COUNT=len(data),DISPLAY=64 if prior else 96)
    with tempfile.TemporaryDirectory(prefix="port1165-") as tmp:
        work=Path(tmp)
        (work/"pilot.sfc").write_bytes(image)
        const["BASE"]=json.dumps(work.as_posix()+"/")
        (work/"test.lua").write_text("".join(f"local {k}={v}\n" for k,v in const.items())+LUA,encoding="utf-8")
        try:
            with (folder/"mesen.log").open("wb") as log:
                proc=subprocess.run([str(a.mesen),"--testRunner",str(work/"test.lua"),str(work/"pilot.sfc"),
                                     "--timeout=10","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                                     "--debug.scriptWindow.allowIoOsAccess=true"],cwd=work,stdout=log,stderr=subprocess.STDOUT,
                                     timeout=20,creationflags=subprocess.CREATE_NO_WINDOW,
                                     env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        finally:
            shutil.copytree(work,folder,dirs_exist_ok=True)
    assert proc.returncode==0 and (folder/"timing.txt").exists(),folder
    keys="offer verify bg16 bg48 map_return first_span tile_start obj_return show line ack_or_reject dmas destinations"
    row=dict(zip(keys.split(),map(int,(folder/"timing.txt").read_text().split(",")),strict=True))
    if fault=="normal":
        row.update(period=1+(row["show"]+prefix-lead*1364)//FRAME_CLOCKS,
                   map_cost=row["tile_start"]-row["first_span"],ack_after_show=row["ack_or_reject"]-row["show"])
    return dict(lead=lead,port=port,rom_bytes=size,fault=fault,**row)


def replay(a,out,frame,reports,inputs):
    if os.environ.get("SALT_LICENSE_SERVER")!="18000@localhost":
        raise RuntimeError("Run the bus replay through the approved FLOAT wrapper")
    board=[a.board/(module+".sv") for module in MODULES]
    plan=a.inputs/"frame957.plans"
    with tempfile.TemporaryDirectory(prefix="bus1165-") as tmp:
        work=Path(tmp)
        for data,name in zip(frame,("previous.hex","current.hex")):
            (work/name).write_text("".join(f"{v:04x}\n" for v, in struct.iter_unpack("<H",data)),encoding="ascii")
        for name in ("expect.hex","candidate.hex"):
            (work/name).write_text("".join(f"{v:02x}\n" for v in independent_reference(*frame)),encoding="ascii")
        shutil.copyfile(plan,work/"plans.txt")
        for file in [*board,PRODUCER,BENCH]:
            shutil.copyfile(file,work/file.name)
        shared=work/"nes_tile_bulk206.sv"
        shared.write_text(share(shared.read_text()),encoding="utf-8")
        def sim(tool,args,name):
            return run_process(a.bin/(tool+".exe"),args,work,out/(name+".log"))
        sim("vlib",["work"],"vlib")
        sim("vlog",["-sv",*[p.name for p in (*board,PRODUCER,BENCH)]],"vlog")
        for row in reports:
            if row["fault"]!="normal":
                continue
            lead=row["lead"]
            key=("port" if row["port"] else "dma")+f"-{lead}-normal"
            events=(out/key/"access.txt").read_text().splitlines()
            with (work/"host.txt").open("w") as stream:
                for event in events:
                    t,access=event.split(" ",1)
                    stream.write(f"{math.ceil(int(t)*HOST_HZ/MASTER_HZ)} {access}\n")
            shutil.copyfile(work/"host.txt",out/key/"host.txt")
            phase=3500 if lead<=6 else 0
            text=sim("vsim",["-c","map_aperture1164_tb","-gBUS_REPLAY=1",f"-gPHASE_PS={phase}",
                             "-do","onerror {quit -code 1}; run -all; quit -f"],key)
            assert "PASS map_aperture1164" in text
            line=next(r for r in text.splitlines() if r.startswith("# RESULT "))
            result={k:int(v) for k,v in (pair.split("=") for pair in line[9:].split())}
            returned=math.ceil(result["return_delay"]*MASTER_HZ/HOST_HZ)
            assert row["map_return"]<=returned<RELEASE_CLOCKS and row["period"]==(1 if lead>=5 else 2),row
            assert row["ack_after_show"]>0 and result["tile_reads"]==192 and result["tile_bytes"]==352
            row.update(rtl=result,collector_return=returned,collector_slack=RELEASE_CLOCKS-returned,
                       event_count=len(events),trace_sha256=sha(out/key/"access.txt"))
    cold={}
    for lead in (6,24):
        dirty=out/f"port-{lead}-stop_upload"/"hidden.bin"
        with tempfile.TemporaryDirectory(prefix="cold1165-") as tmp:
            local=Path(tmp)/"cold"
            try:
                cold[lead]=cold_restore(a.mesen,a.legacy_client_trace,a.legacy_packets,dirty,local)
            finally:
                if local.exists():
                    shutil.copytree(local,out/f"cold-{lead}")
    source=[*inputs,plan,*board,BENCH,PRODUCER,Path(__file__),ROOT/"tools/measure_nes_aperture1164.py",
            ROOT/"tools/measure_nes_sparse1163.py"]
    traces = [a.trace/f"phase{lead}-timed-receipt{suffix}.hex" for lead in (6,24) for suffix in ("","-tile")]
    assert len(reports)==32
    for lead in (6,24):
        port,dma=[r for r in reports if r["lead"]==lead and r["fault"]=="normal"]
        assert port["port"] and not dma["port"]
        assert port["first_span"]==dma["first_span"] and port["map_cost"]<dma["map_cost"]
        assert port["ack_or_reject"]<dma["ack_or_reject"] and port["line"]<=246
    result=dict(scope=__doc__,provenance={p.name:sha(p) for p in source+traces},
                limits=["two recorded pages, independent external reference and fixed four-descriptor contract",
                        "sideband start, STOP and display ACK are test signals, not board integration",
                        "sequential bus-event replay with modeled PSRAM and CPU traffic, not physical FPS",
                        "cold replay from reset uses archived MMC643 client"],
                cpu=reports,cold_restore=cold)
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")



def main(a):
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    inputs=[a.inputs/f"frame{g}.metadata" for g in (PREVIOUS,FIXTURE_GENERATION)]
    frame=[p.read_bytes()[FIXTURE_OFFSET:FIXTURE_OFFSET+MAP_BYTES] for p in inputs]
    ranges=spans(*frame,0)
    assert len(ranges)==24 and sum(r-l for l,r in ranges)==76 and all(2<=r-l<=6 for l,r in ranges)
    oracle=independent_reference(*frame)
    reports=[]
    for lead in (6,24,5,4):
        trace_lead=min(24,max(6,lead))
        def dump(suffix):
            p=a.trace/f"phase{trace_lead}-timed-receipt{suffix}.hex"
            return bytes(int(v,16) for v in p.read_text().split())
        tiles=dump("-tile")
        packet=dump("")
        assert len(tiles)==352 and packet==oracle*2
        data=[tiles[:16],tiles[16:64],packet,tiles[64:]]
        heads=[struct.pack("<4HI",kind*256+1,length,offset,FIXTURE_GENERATION,1701+i)
               for i,(kind,length,offset) in enumerate(CHUNKS)]
        for port in (True,False):
            row=run(a,out,lead,port,frame,data,heads)
            print(row,flush=True)
            reports.append(row)
        if lead<6:
            continue
        for fault in ("reference","address","data","identity","overlap","token","base","partial",
                      "stop_upload","stop_check","stop_tile","stop_show"):
            reports.append(run(a,out,lead,True,frame,data,heads,fault))
    (out/"cpu.json").write_text(json.dumps(reports,indent=2)+"\n",encoding="utf-8")
    replay(a,out,frame,reports,inputs)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("out","inputs","trace","mesen","board","bin","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+key,required=True,type=Path)
    main(p.parse_args())
