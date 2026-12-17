# SPDX-License-Identifier: MIT
"""Join precompiled map and shared-ROM tile traces at the native DMA consumer."""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from receiver_nes1205 import image
from report_nes_split1204 import load_pages, scene, rows
from replay_nes_board1183 import transfers, routine
from test_nes_residency1205 import P, BENCH, HISTORY


def records(path,stride):
    changes = defaultdict(list)
    for line in path.read_text().splitlines():
        st,g,a,b,end = line.split()
        if int(st)!=stride:
            continue
        g=int(g)
        u,v=int(a,16),int(b,16)
        assert u==v
        changes[g].append((u,v,int(end)))
    return changes


def supply(path,stride):
    payload, times = defaultdict(list), {}
    for line in path.read_text().splitlines():
        label,st,g,*args = line.split()
        if int(st)!=stride:
            continue
        g=int(g)
        if label=="T":
            k,s,data,at = args
            payload[g].append((int(k),int(s),bytes.fromhex(data)))
        else:
            assert label=="F" and g not in times
            times[g]=list(map(int,args))
    return payload,times


def tilelist(file,bank,slots):
    file.write(struct.pack("<H",len(slots)))
    for (kind,s),(_,data) in sorted(slots.items()):
        addr=bank*0x4000+(0x9000 if kind else 0)+s*len(data)
        file.write(struct.pack("<HB",addr,len(data))+data)


def stage(wd,rtl,stride,lead,contest,delay,stream=None):
    pages,oracle,h=load_pages(P)
    _,needed,side=scene(P,oracle,h)
    trace=[r for r in rows(HISTORY) if r[0]==stride]
    changes=records(rtl/"map.txt",stride)
    key=lead if stream is None else stream.tile_key(lead)
    tiles,times=supply(rtl/f"tiles{key}-{contest}.txt",stride)
    if stream is not None:
        pages,side,times=stream.prepare(pages,side,times)
    summary={}
    if stream is not None and stream.prefix:
        changes=stream.schedule(wd,changes)
    old=906
    maps=[pages[906],pages[905]]
    with (wd/"maps.bin").open("wb") as f,(wd/"side.bin").open("wb") as out:
        out.write(b"".join(side[906][:2]))
        for _,g,bank,cold,count,chunks,ticks in trace:
            assert times[g][0]==bank
            if cold:
                f.write(pages[g])
                tilelist(f,bank,needed[g])
                continue
            prev=maps[bank]
            raw=changes[g]
            assert len(raw)==count and sum(x[2] for x in raw)==chunks
            assert all(x[2]==int(i%128==127 or i+1==count) for i,x in enumerate(raw))
            assert {u>>8:u&255 for u,_,_ in raw}=={i:v for i,v in enumerate(pages[g]) if v!=prev[i]}
            maps[bank]=pages[g]
            scan=math.ceil(ticks*21477272/84000000)
            if stream is not None and stream.prefix:
                scan=stream.drained[g]
            # Controlled sensitivity: withhold BOTH compiled inputs after each
            # ACK. The first release stays locked to the selected beam phase.
            wait = delay if g > 907 else 0
            f.write(struct.pack("<HBIH",g,bank,scan+wait,count))
            for a,b,_ in raw:
                for value in (a,b):
                    f.write(struct.pack("<HB",value>>8,value&255))
            f.write(pages[g])
            tilelist(f,bank,needed[g])
            old_meta=pages[old]+b"".join(side[old])
            new_meta=pages[g]+b"".join(side[g])
            runs=transfers(bank,tiles[g],old_meta,new_meta,False)
            if getattr(stream,"runtime_list",None):
                runs,body=stream.descriptor(g,bank,tiles[g],side,runs,needed)
            else:
                # Merge only strictly contiguous VRAM destinations in this bank.
                body=routine(runs,reuse_channel=True,group_blank=True,visible_budget=True,
                             fast_side=getattr(stream,"fast_side",False),
                             paired_side=getattr(stream,"paired_side",False),
                             prime=getattr(stream,"prime",False),
                             map_permit=getattr(stream,"map_permit",False),
                             gap_pair=getattr(stream,"gap_pair",False),
                             reuse_pair=getattr(stream,"reuse_pair",False),
                             early_length=getattr(stream,"early_length",False),
                             late_status=getattr(stream,"late_status",True),
                             beam_first=getattr(stream,"beam_first",False),
                             zero_address=getattr(stream,"zero_address",False))
                # Read the staged bytes over the cartridge bus, not WRAM.
                bank_set = bytes.fromhex("a9 7e 8d 44 43")
                if getattr(stream,"prime",False):
                    assert body.count(bank_set)==0
                else:
                    assert body.count(bank_set)==1
                body=body.replace(bank_set,bytes.fromhex("a9 42 8d 44 43"))
            ready=times[g][1]+wait
            out.write(struct.pack("<IHH",ready,len(body),len(runs))+body)
            for kind,addr,buf in runs:
                out.write(struct.pack("<BHH",kind,addr,len(buf))+buf)
            out.write(new_meta[4096:5152])
            summary[g]=[scan,*times[g],count,len(runs)]
            old=g
    return summary


def run(args,stream=None):
    args.out.mkdir()
    rom,entry=image(args.continuous,stream is not None and stream.prefix,
                    fast_blank=getattr(args,"fast_blank",False),
                    echo_registers=getattr(args,"echo_registers",False),
                    service=getattr(stream,"service",None),recovery=getattr(stream,"recovery",None))
    trace=getattr(stream,"trace",False)
    if trace:
        rom=bytearray(rom)
        for address,base in ((0x52,906),(0x54,905)):
            init=struct.pack("<BHBH",0xa9,base,0x8d,address)
            assert rom.count(init)==1
            rom=rom.replace(init,struct.pack("<BHBH",0xa9,base-904,0x8d,address))
    tb=BENCH.parent
    for stride in args.strides:
        for lead in args.leads:
            for contest in args.modes:
                dst=args.out/f"s{stride}-p{lead}-c{contest}"
                dst.mkdir()
                with tempfile.TemporaryDirectory(prefix="cpu1205-") as tmp:
                    wd=Path(tmp)
                    summary=stage(wd,args.rtl,stride,lead,contest,round(args.delay_ms*21477.272),stream)
                    (dst/"inputs.json").write_text(json.dumps(summary))
                    lua=(tb/"map_side1183.lua").read_text()
                    lua=lua.replace("local base=...", "local base=...; local window,index")
                    lua=lua.replace("local src=0xa000","window='';index=1")
                    lua=lua.replace("load(src,bytes);src=src+len","window=window..bytes")
                    lua=lua.replace(" check=function()", """ read=function(a)
  assert(emu.getState().masterClock-start>=ready and a==0x42a000+index-1 and index<=#window,"side order")
  index=index+1;return window:byte(index-1)
 end,
 check=function()
  assert(index==#window+1,"short side")""")
                    if getattr(stream,"runtime_list",None):
                        lua=stream.monitors(lua)
                    (wd/"side.lua").write_text(lua)
                    dma=(tb/"dma_timeline1191.lua").read_text().replace("0x7e19ff","0x7e1bff")
                    dma=dma.replace("0x7ea000,0x7effff","0x42a000,0x42ffff")
                    (wd/"dma.lua").write_text(dma)
                    (wd/"test.sfc").write_bytes(rom)
                    params=dict(COUNT=len(summary),ENTRY=entry,BASE=json.dumps(wd.as_posix()+"/"),LEAD=lead)
                    if trace:
                        params["TRACE"]="true"
                    if stream is not None:
                        params["CADENCE"]=stream.cadence
                        params["PREFIX"]="true" if stream.prefix else "false"
                    if hasattr(stream,"queue"):
                        stream.queue(wd,lead)
                        params["QUEUE"]="true"
                    script=(tb/"residency1205.lua").read_text()
                    if getattr(stream,"stop_after_pair",False):
                        marker="bind(cb.read,0x6060,0x6060,function()return 1 end)"
                        assert script.count(marker)==1
                        script=script.replace(marker,"""local stopped=false
bind(cb.write,0x2104,0x2104,function() if g==975 then stopped=true end end)
bind(cb.read,0x6060,0x6060,function()
  if stopped then assert(not shown and not next(ack));return 0 end
  return 1
end)""")
                    if getattr(stream,"runtime_list",None):
                        script=stream.instrument(script)
                    (wd/"test.lua").write_text("".join(f"local {k}={v}\n" for k,v in params.items())+script)
                    limit=int(os.environ.get("NES_RESIDENCY_TIMEOUT",150))
                    with (dst/"mesen.log").open("wb") as log:
                        proc=subprocess.run([args.mesen,"--testRunner",wd/"test.lua",wd/"test.sfc",
                            f"--timeout={limit}","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                            "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                            cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=limit+25,
                            env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                    for name in ("events","list.log","sides.txt","dma-events","oam-port","error","access","queue.log"):
                        if (wd/name).exists():
                            shutil.copy(wd/name,dst)
                    if (dst/"error").exists():
                        raise ValueError((dst/"error").read_text())
                    assert not proc.returncode and [r[0] for r in rows(dst/"events")]==list(summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("mesen",type=Path)
    parser.add_argument("--strides",type=int,nargs="+",default=[2,1])
    parser.add_argument("--leads",type=int,nargs="+",default=[6,24])
    parser.add_argument("--modes",type=int,nargs="+",default=[1,0])
    parser.add_argument("--continuous",action="store_true")
    parser.add_argument("--delay-ms",type=float,default=0)
    run(parser.parse_args())
