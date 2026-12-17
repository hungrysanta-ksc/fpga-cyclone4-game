# SPDX-License-Identifier: MIT
"""In-place handoff from the direct receiver to the original MMC643 client.

The CPU executes one linked LoROM. The queue host, reset handshake and E1
producer are test fixtures. No WRAM, OAM or VRAM injection after startup.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile

from measure_nes_aperture1164 import once, sha
from replay_nes_list1240 import Dynamic
from replay_nes_board1183 import transfers
from replay_nes_residency1205 import supply, tilelist
from report_nes_oam1242 import load, load_pages, scene, P
from receiver_nes1205 import image

TB=Path(__file__).resolve().parents[1]/"tests/nes-functional"
LEGACY=P/"nes-output664/base1"
PACKETS=P/"nes-tail646/evidence/base1/packets.jsonl"
OLD="fa6675dec818074dc337201c739540bc58d5a369fba2a2e2085c19b0e1ab652e"
FIRST=909


class Recovery:
    @staticmethod
    def handoff(c):
        # Reject can be called inside a subroutine in 8- or 16-bit mode.
        # The legacy entry initializes SP, DB and DP itself.
        c.store(0x2100,128)
        c.store(0x420c,0)
        c.emit(0xc2,0x10)
        # Never reuse an old ready packet. Require a stopped transport,
        # followed by release, an empty queue and a final STOP check.
        for label,addr,mask,branch in (("halted",0x6001,128,0xd0),
                                        ("released",0x6001,128,0xf0),
                                        ("empty",0x6000,1,0xf0)):
            c.absolute(0xa2,0xffff)
            c.label("await_"+label)
            c.absolute(0xad,addr)
            c.emit(0x29,mask)
            c.branch(branch,label)
            c.emit(0xca)
            c.branch(0xd0,"await_"+label)
            c.branch(0x80,"blocked")
            c.label(label)
        c.absolute(0xad,0x6001)
        c.branch(0x30,"blocked")
        c.absolute(0x4c,0x8000)
        c.label("blocked")
        c.emit(0xdb)

    @staticmethod
    def link(base,code):
        client=LEGACY/"client.sfc"
        assert sha(client)==OLD
        data=bytearray(client.read_bytes())
        offset=base-0x8000
        assert offset+len(code)<=0x7fc0 and set(data[offset:0x7fc0])=={255}
        assert data[0x7ffc:0x7ffe]==b"\0\x80"
        data[offset:offset+len(code)]=code
        struct.pack_into("<H",data,0x7ffc,base)
        return data


class Direct(Dynamic):
    runtime_list="double"
    oam_tail=overlap=compact_prefix=fixed_map=reuse_pair=prime=True


def full_packets(out,pages,side,needed):
    # Reconstruct the retained tile images from the captured E1 writes.
    # No earlier frame is displayed during restart. Send complete section
    # contents on both banks, then the unexpanded next differential frame.
    source={}
    for raw in PACKETS.read_text().splitlines():
        _,_,h,b=json.loads(raw)
        packet=bytes.fromhex(h)
        g=int.from_bytes(packet[8:10],"little")
        if g>FIRST+2:break
        source.setdefault(g,[]).append((packet,bytes.fromhex(b)))
    banks=[[bytearray(4096),bytearray(4096)] for _ in range(2)]
    seq=0
    output=[]
    for g,packets in source.items():
        bank=banks[g%2]
        for p,data in packets:
            if p[0]==7:
                at=int.from_bytes(p[10:12],"little")
                assert len(data)==int.from_bytes(p[14:16],"little")
                bank[p[1]][at:at+len(data)]=data
        if g<FIRST:continue
        for (obj,slot),(_,data) in needed[g].items():
            assert bank[obj][len(data)*slot:len(data)*(slot+1)]==data
        for key,data in zip(("map","colors636","expected"),(pages[g],b"".join(side[g][:2]),side[g][2])):
            name=f"{key}-{g}.bin"
            assert (LEGACY/name).read_bytes()==data
            (out/name).write_bytes(data)
        with (out/f"tiles-{g}.bin").open("wb") as f:
            tilelist(f,0,needed[g])
        begin=bytearray(packets[0][0])
        end=packets[-1][0]
        assert begin[0]==1 and end[0]==3
        num=g-FIRST+1
        struct.pack_into("<I",begin,20,num-1)
        records=[(begin,b"")]
        if num<=2:
            bg,obj,mp,pal,oam,table=struct.unpack_from("<6H",end,16)
            assert (mp,pal,oam,table)==(4096,512,544,1754) and end[38]==2
            for k,length in enumerate((bg,obj)):
                assert 0<length<=2048
                records.append((struct.pack("<BBHIIHHI",7,k,0,0,g,4,length,0),bank[k][:length]))
            # Convert the canonical 32-tile raw data to the two-row shape
            # accepted by this client. Keep the remaining scroll and table.
            hd=side[g][2]
            packed=hd[:1121]+b"".join(hd[i:i+2] for plane in range(3) for row in range(2)
                         for i in range(1121+plane*16+2*row,3169,64))+hd[3169:]
            assert len(packed)==table
            for k,data in enumerate((pages[g],side[g][0],side[g][1],packed),2):
                chunk=192 if k==2 else 240
                for at in range(0,len(data),chunk):
                    block=data[at:at+chunk]
                    records.append((struct.pack("<BBHIIHH",2,k,0,0,g+(at<<16),len(block),0)+block,b""))
        else:
            records.extend(packets[1:-1])
        records.append((end,b""))
        for i,(header,data) in enumerate(records):
            p=bytearray(header)
            struct.pack_into("<HI",p,2,i,num)
            if p[0]==9:
                # Rebind the retained OAM reference to the full ACK for
                # this bank in the new session, never to the aborted epoch.
                assert num==3 and len(p)==132 and struct.unpack_from("<I",p,128)[0]==g-906
                struct.pack_into("<I",p,128,num-2)
            if p[0]==7:
                struct.pack_into("<I",p,16,seq)
                seq+=1
            assert len(p)<=256 and int.from_bytes(p[8:10],"little")==g
            output.append(p.hex()+"\t"+data.hex()+"\n")
    (out/"arrivals.tsv").write_text("".join(output))


def direct(out,lead,pages,side,needed,recovery=Recovery):
    stream=object.__new__(Direct)
    stream.log=load(P/"nes-window1220/cap01/collected.txt")
    data,entry=image(True,True,True,True,stream.service,recovery=recovery)
    for address,base in ((0x52,906),(0x54,905)):
        init=struct.pack("<BHBH",0xa9,base,0x8d,address)
        assert data.count(init)==1
        data=data.replace(init,struct.pack("<BHBH",0xa9,base-904,0x8d,address))
    (out/"test.sfc").write_bytes(data)
    tiles,_=supply(P/f"nes-window1215/rtl01/tiles{lead}-1.txt",1)
    trace=(P/"nes-window1217/output.txt").read_text().splitlines()
    with (out/"maps.bin").open("wb") as f,(out/"side.bin").open("wb") as s,(out/"queue.bin").open("wb") as q:
        q.write(struct.pack("<I",0))
        s.write(b"".join(side[906][:2]))
        for g in range(905,FIRST+1):
            bank=g%2
            if g<907:
                f.write(pages[g]);tilelist(f,bank,needed[g])
                continue
            changes=stream.log[g]["W"]
            assert 0<len(changes)<=128
            f.write(struct.pack("<HBIH",g,bank,0,len(changes)))
            for _,a,v,b,w in changes:
                assert (a,v)==(b,w)
                f.write(struct.pack("<HBHB",a,v,b,w))
            f.write(pages[g]);tilelist(f,bank,needed[g])
            plan=transfers(bank,tiles[g],bytes(5152),bytes(5152),False)
            runs,body=stream.descriptor(g,bank,tiles[g],side,plan,needed)
            s.write(struct.pack("<IHH",0,len(body),len(runs))+body)
            for kind,a,b in runs:
                s.write(struct.pack("<BHH",kind,a,len(b))+b)
            s.write(b"".join(side[g][:2]))
            p=bytes.fromhex(trace[g-907])
            q.write(struct.pack("<I",0)+p[1:38]+p[47:59])
    return stream,entry


def fallback(out):
    src=(LEGACY/"capture.lua").read_text(encoding="utf8")
    src=re.sub(r"^local ROOT=.*$", "local ROOT,watch,watchEvent=...",src,flags=re.M)
    src=once(src,"local POISON=true","local POISON=false")
    src=once(src,"and 53 or (FAULT-905)", "and 3 or (FAULT-905)")
    src=src[:src.index("local sequence=0;")]+(TB/"full1243.lua").read_text()+src[src.index("checkedMem527(function(a,v)\n if a==0x6000"):]
    src=once(src,"   commits=commits+1;",'   check_tiles(pw(8),word(0x1020));commits=commits+1;')
    # Do not let a dormant probe consume a warm queue transaction.
    src=src.replace("emu.addMemoryCallback(","watch(").replace("emu.addEventCallback(","watchEvent(")
    (out/"legacy.lua").write_text(src)


def prepare(out,lead,mode,pages,side,needed,recovery=Recovery):
    out.mkdir()
    full_packets(out,pages,side,needed)
    fallback(out)
    if mode=="stale":
        # Negative control: mutate just the origin ACK, not the packet ID.
        path=out/"arrivals.tsv"
        lines=path.read_text().splitlines(keepends=True)
        i,=(j for j,line in enumerate(lines) if line.startswith("0904"))
        assert lines[i][256:264]=="01000000"
        lines[i]=lines[i][:256]+"05000000"+lines[i][264:]
        path.write_text("".join(lines))
        path=out/"legacy.lua"
        src=once(path.read_text(),"commits==(MODE=='normal'and 3 or (FAULT-905))","commits==2")
        src=once(src,"not rejected==(MODE=='normal')","rejected and lastStatus==224")
        path.write_text(src)
    if mode=="clean":
        shutil.copy(LEGACY/"client.sfc",out/"test.sfc")
        root=json.dumps(out.as_posix()+"/")
        (out/"test.lua").write_text(f'local base={root}\nassert(loadfile(base.."legacy.lua"))(base,emu.addMemoryCallback,emu.addEventCallback)\n')
        return
    stream,entry=direct(out,lead,pages,side,needed,recovery)
    src=(TB/"map_side1183.lua").read_text()
    src=once(src,"local base=...", "local base=...;local window,index,accept_poll")
    src=once(src,"local src=0xa000","window='';index=1;accept_poll=nil")
    src=once(src,"load(src,bytes);src=src+len","window=window..bytes")
    src=once(src,"return emu.getState().masterClock-start>=ready and 1 or 0",
             "accept_poll=emu.getState().masterClock-start>=ready;return accept_poll and 1 or 0")
    src=once(src," check=function()", """ read=function(a)
  assert(accept_poll and a==0x42a000+index-1 and index<=#window)
  index=index+1;return window:byte(index-1)
 end,
 check=function()
  assert(index==#window+1)""")
    src=stream.monitors(src)
    src=once(src,"  return v\n end,\n check", """  if g==FAULT and CASE=="limit" and b==2 then return 33 end
  if g==FAULT and CASE=="mirror" and i==138 then return v~16 end
  return v
 end,
 check""")
    (out/"side.lua").write_text(src)
    shutil.copy(TB/"service1218.lua",out/"queue.lua")
    dma=(TB/"dma_timeline1191.lua").read_text().replace("0x7ea000,0x7effff","0x42a000,0x42ffff")
    (out/"dma.lua").write_text(dma)
    lua=(TB/"residency1205.lua").read_text()
    lua=once(lua,"local function bind(kind,a,b,fn)",(TB/"handoff1243.lua").read_text()+"\nlocal function bind(kind,a,b,fn)")
    lua=once(lua,"  if done then return end","  if canceled then return end\n  if done then return end")
    lua=once(lua,'function()error("CPU rejected "..g)end',"""function()
 assert(g==FAULT and not shown and not next(ack) and frames==2)
 cancel();events:flush()
end""")
    lua=once(lua," if not PREFIX then return t>=scan and 1 or 0 end", """ if not PREFIX then
   if emu.getState()["ppu.scanline"]~=120-LEAD then return 0 end
   return t>=scan and 1 or 0
 end""")
    lua=once(lua," return data:byte(pos+(plane<2 and (a&1) or 2))",""" local v=data:byte(pos+(plane<2 and (a&1) or 2))
 if g==FAULT and CASE=="map" and plane==3 and i==2 then return v~1 end
 return v""")
    lua=once(lua,"bind(cb.read,0x6060,0x6060,function()return 1 end)", """local stopped=false
bind(cb.write,0x2104,0x2104,function()
 if g==FAULT and (CASE=="stop" or CASE=="reblock" or CASE=="stale") then stopped=true end
end)
bind(cb.read,0x6060,0x6060,function()return stopped and 0 or 1 end)""")
    lua=once(lua," if queue then queue.check() end","")
    label="bind(cb.write,0x6062,0x6062,function()"
    lua=once(lua,label,label+"\n queue.check()")
    lua=stream.instrument(lua)
    lua=once(lua,"local stopped=false","""local stopped=false
local read=side.read
side.read=function(a)
 local v=read(a)
 if stopped then return v~255 end
 return v
end""")
    pre=f'BASE={json.dumps(out.as_posix()+"/")}; ENTRY={entry}; LEAD={lead}; TRACE=true; QUEUE=true; COUNT=3; FAULT={FIRST}; CASE="{mode}"\n'
    (out/"test.lua").write_text(pre+lua)


def run(out,mesen,modes,leads,recovery=Recovery):
    out=out.resolve()
    out.mkdir()
    pages,oracle,h=load_pages(P)
    assert pages==oracle
    _,needed,side=scene(P,oracle,h)
    for mode in modes:
        for lead in (leads[:1] if mode=="clean" else leads):
            with tempfile.TemporaryDirectory(prefix="n1243-") as tmp:
                wd=Path(tmp)/"case"
                prepare(wd,lead,mode,pages,side,needed,recovery)
                with (wd/"mesen.log").open("wb") as log:
                    p=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"test.sfc"),
                        "--timeout=80","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                        "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                        cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=95,creationflags=subprocess.CREATE_NO_WINDOW,
                        env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                wd=Path(shutil.copytree(wd,out/f"{mode}-{lead}"))
            for name in ("error","map-error.txt","callback-error.txt"):
                if (wd/name).exists():raise ValueError((wd/name).read_text())
            assert p.returncode==0 and (wd/"result.json").exists(),wd
            print(mode,lead,(wd/"result.json").read_text(),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("mesen",type=Path)
    parser.add_argument("--modes",nargs="+",default=["clean","stop","limit","mirror","map","reblock"])
    parser.add_argument("--leads",type=int,nargs="+",default=[6,24])
    run(**vars(parser.parse_args()))
