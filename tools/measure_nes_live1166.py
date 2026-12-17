# SPDX-License-Identifier: MIT
"""Live page -> M4 sparse writes + independent witness -> shared-window replay."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import struct
import tempfile

import probe_nes_planner285 as m4
import measure_nes_port1165 as snes
from measure_nes_aperture1164 import (HOST_HZ, MASTER_HZ, RELEASE_CLOCKS, BENCH,
                                      MODULES, ROOT, sha, share, independent_reference,
                                      run_process, cold_restore)
from unicorn import UC_HOOK_CODE

SOURCE = ROOT/"tools/nes_live1166.c"
RTL = ROOT/"src/nes/rtl/nes_map_stream1166.sv"
SPI_HZ = 2_625_000


def arm_run(a):
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    m4.build(out, extension=SOURCE, roots=("cancel1166","acknowledge1166","records1166","reference1166"))
    arm = m4.Planner(out/"planner.elf", None)
    # The diagnostic trace stub is bx lr. Skip Python instruction accounting
    # on warmup frames, preserving all M4 execution and resident commits.
    arm.uc.hook_del(arm.instruction_hook)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    arm.call("reset285", [])
    pal = a.inputs/"palette.bin"
    arm.uc.mem_write(arm.symbols["palette285"], pal.read_bytes())
    address = arm.symbols["video285"]+arm.call("layout285",[0])+2048
    source = hashlib.sha256()
    costs = {}
    frames = {}

    def call(name,args=(),expected=1):
        before = arm.instructions
        rc = arm.call(name,args)
        if expected is not None:
            assert rc == expected, (name,rc,frame)
        return arm.instructions-before

    for frame in range(905,958):
        if frame==955:
            arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x08000000,end=0x0800ffef)
            arm.uc.ctl_remove_cache(0x08000000,0x0800ffff)
        path,records=m4.wire(frame,a.wire)
        source.update(path.read_bytes())
        arm.uc.mem_write(0x20028000,records)
        call("load285",[0x20028000,len(records)])
        begin=call("begin285")
        plan=call("plan285",[4])
        page=bytes(arm.uc.mem_read(address,1536))
        # These captures are assertions only. They never supply device bytes.
        assert page==(a.inputs/f"frame{frame}.metadata").read_bytes()[2048:3584],frame
        if frame>=955:
            frames[frame]=page
            (out/f"page{frame}.bin").write_bytes(page)
        if frame==957:
            assert arm.word("calls285")==13
            costs.update(begin=begin,planner=plan)
            for args in ([38,955],[37,956]):
                call("records1166",args,0)
                call("reference1166",args,0)
            args=[37,955]
            costs["pairs"]=call("records1166",args)
            pairs=bytes(arm.uc.mem_read(arm.symbols["wire1166"],160))
            # Deliberately erase the primary stream before generating the reference.
            arm.uc.mem_write(arm.symbols["wire1166"],bytes(160))
            costs["reference"]=call("reference1166",args)
            reference=bytes(arm.uc.mem_read(arm.symbols["check1166"],132))
            oracle=independent_reference(frames[955],page)
            assert reference==oracle and len(oracle)==132
            assert pairs[:6]==oracle[:6] and pairs[6:8]==b"\x26\x80"
            rebuilt=bytearray(frames[955])
            for idx,value in struct.iter_unpack("<HH",pairs[8:]):
                struct.pack_into("<H",rebuilt,idx*2,value)
            assert rebuilt==page
            (out/"burst.bin").write_bytes(pairs+reference)
            (out/"plan.bin").write_bytes(arm.uc.mem_read(arm.symbols["output285"],arm.word("output_size285")))
            call("cancel1166",expected=None)
            call("records1166",args,0)
            call("reference1166",args,0)
            break
        call("commit285")
        ack=call("acknowledge1166",[37])
        if frame==955:
            costs["prior_ack_copy"]=ack
    result=dict(elf=sha(out/"planner.elf"),wire_sha256=source.hexdigest(),sources=53,
                arm_instructions=costs,burst=sha(out/"burst.bin"),plan_bytes=(out/"plan.bin").stat().st_size,
                size=(out/"size.log").read_text().splitlines()[-1].split()[:3],
                page_sha256={k:hashlib.sha256(v).hexdigest() for k,v in frames.items()})
    (out/"arm.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result,flush=True)


def master(host):
    return math.ceil(host*MASTER_HZ/HOST_HZ)


def tile_plan(work, plan, rom, gen=957):
    from run_nes_geometry230 import ROM_SHA
    assert sha(rom)==ROM_SHA
    chr_bytes=rom.read_bytes()[16+262144:]
    assert len(chr_bytes)==131072
    dump(work/"chr.hex",chr_bytes)
    length,count=struct.unpack_from("<HB",plan)
    assert length+3==len(plan) and count==(12 if gen==956 else 13)
    i=3
    tiles=bytearray()
    reads=0
    with (work/"plans.txt").open("w") as fp:
        for _ in range(count):
            op,generation=struct.unpack_from("<BH",plan,i)
            assert generation==gen-904 and op in (128,129,130)
            i+=3
            kind=op-128
            slot=tag=mask=0
            if kind!=2:
                slot,tag=struct.unpack_from("<HH",plan,i)
                i+=4
                mask=255
                if kind==1:
                    mask=plan[i]
                    i+=1
            fp.write(f"{kind},{slot},{tag},{mask}\n")
            for y in range(8):
                for plane in range(2):
                    present=bool(mask & (1<<y))
                    reads+=int(present)
                    tiles.append(chr_bytes[tag*16+plane*8+y] if present else 0)
            if kind==1:
                tiles.extend(bytes(16))
    assert i==len(plan) and len(tiles)==(320 if gen==956 else 352)
    return bytes(tiles),reads


def dump(path,data):
    path.write_text("".join(f"{v:02x}\n" for v in data),encoding="ascii")


def measure(a,early=None,*,gen=957,recover=None):
    assert gen in (956,957)
    prior=gen==956
    chunks=snes.PRIOR_CHUNKS if prior else snes.CHUNKS
    assert os.environ.get("SALT_LICENSE_SERVER")=="18000@localhost"
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    ar=json.loads((a.arm/"arm.json").read_text())
    costs=ar.get("arm_instructions")
    plan=(a.arm/"plan.bin").read_bytes()
    burst=(a.arm/"burst.bin").read_bytes()
    frame=[(a.arm/f"page{g}.bin").read_bytes() for g in (gen-2,gen)]
    assert sha(a.arm/"burst.bin")==ar["burst"] and len(burst)==(80 if prior else 292)
    oracle=independent_reference(*frame)
    if prior:
        oracle=struct.pack("<4H",37,gen-2,gen,8)+oracle[8:]
    assert oracle==burst[len(burst)//2 if prior else 160:]
    board=[a.board/(m+".sv") for m in MODULES]
    include=BENCH.with_name("live1166.svh")
    trials=[]
    cold={}
    with tempfile.TemporaryDirectory(prefix="nes1166-") as tmp:
        work=Path(tmp)
        tiles,reads=tile_plan(work,plan,a.rom,gen)
        dump(work/"burst.hex",burst)
        for name in ("expect","candidate"):
            dump(work/f"{name}.hex",oracle)  # scoreboard only
        for file in [*board,BENCH,include,RTL]:
            shutil.copyfile(file,work/file.name)
        bulk=work/"nes_tile_bulk206.sv"
        # Keep both BG chunks ahead of the map. A waiting OBJ closes BG first.
        shared=share(bulk.read_text())
        assert shared.count("map_begin && state==CHECK")==1
        assert shared.count("sgen,sslot,slength}")==1
        shared=shared.replace("sgen,sslot,slength}", "sgen,sslot,sending?slength:{5'd0,plan_kind==1}}")
        bulk.write_text(shared.replace("map_begin && state==CHECK",
                                      "map_begin && word_valid && wend && wkind && wlength[0] && state==CHECK"))
        def sim(tool,args,name):
            return run_process(a.bin/(tool+".exe"),args,work,out/(name+".log"))
        sim("vlib",["work"],"vlib")
        sim("vlog",["-sv","+define+LIVE1166",*(["+define+PRIOR1170"] if prior else []),*(["+define+EARLY1167"] if early else []),*[p.name for p in (*board,RTL,BENCH)]],"vlog")

        def replay(phase,delay,mode,key):
            text=sim("vsim",["-c","map_aperture1164_tb",f"-gPHASE_PS={phase}",f"-gARM_DELAY={delay}",
                             f"-gBUS_REPLAY={int(mode=='cpu')}",f"-gSTOP_CASE={2 if mode=='partial' else int(mode=='stop')}",
                             "-do","onerror {quit -code 1}; run -all; quit -f"],key)
            assert "PASS map_aperture1164" in text
            line=next(r for r in text.splitlines() if r.startswith("# RESULT "))
            result={k:int(v) for k,v in (pair.split("=") for pair in line[9:].split())}
            if mode=="cpu":
                result["polls"]=int(next(r for r in text.splitlines() if r.startswith("# POLL_COUNT ")).split()[-1])
            return result

        per_byte=HOST_HZ*8//SPI_HZ
        assert per_byte==256
        plan_clocks=master(len(plan)*per_byte)
        # In the best case pair creation overlaps the 99-byte plan, and the
        # reference scan overlaps the 160-byte pair transfer. No IRQ gaps.
        if early:
            policies=[(key,0,clocks) for key,clocks in early.items()]
        else:
            assert costs["pairs"]<=len(plan)*per_byte and costs["reference"]<=160*per_byte
            build=costs["pairs"]+costs["reference"]
            policies=[("overlap",0,0),("serial",build,0),
                      ("planner",build,costs["begin"]+costs["planner"])]
        for policy,delay,pre in policies:
            prefix=pre if early else plan_clocks+master(pre)
            folder=out/policy
            folder.mkdir()
            for lead,phase in ((24,0),(6,3500)):
                key=f"{policy}-{lead}"
                initial=replay(phase,delay,"drain",key+"-scan")
                def readback(name):
                    return bytes(int(x,16) for x in (work/f"{name}.hex").read_text().split())
                packet=readback("bus")
                actual=readback("tile")
                assert actual==tiles and packet==oracle*2 and initial["tile_reads"]==reads
                data=[actual[:16],actual[16:64],packet]
                off=64
                for _,length,_ in chunks[3:]:
                    data.append(actual[off:off+length])
                    off+=length
                assert off==len(actual)
                heads=[struct.pack("<4HI",kind*256+1,length,offset,gen,1701+i-(len(chunks) if prior else 0))
                       for i,(kind,length,offset) in enumerate(chunks)]
                def run(fault):
                    return snes.run(a,folder,lead,True,frame,data,heads,fault,
                                    map_at=master(initial["ready_delay"]),prefix=prefix,prior=prior)
                row=run("normal")
                trace=folder/f"port-{lead}-normal"/"access.txt"
                with (work/"host.txt").open("w") as fp:
                    for event in trace.read_text().splitlines():
                        t,access=event.split(" ",1)
                        fp.write(f"{math.ceil(int(t)*HOST_HZ/MASTER_HZ)} {access}\n")
                rtl=replay(phase,delay,"cpu",key+"-bus")
                assert (early or rtl["ready_delay"]==initial["ready_delay"]) and rtl["tile_reads"]==reads
                elapsed=prefix+master(rtl["return_delay"])
                row.update(policy=policy,rtl=rtl,prefix=prefix,collector_clocks=elapsed,margin=RELEASE_CLOCKS-elapsed,
                           display_clocks=prefix+row["show"],ack_clocks=prefix+row["ack_or_reject"],
                           trace_sha256=sha(trace))
                print(key,elapsed,row["margin"],row["period"],row["line"],flush=True)
                if prior:
                    row["guards"]={}
                    for fault in ("reference","data","stop_check","stop_upload"):
                        bad=run(fault)
                        assert bad["show"]==-1
                        row["guards"][fault]=bad["destinations"]
                elif policy==policies[0][0]:
                    stop=replay(phase,delay,"stop",key+"-stop")
                    assert stop["stop"]==1 and stop["return_delay"]==0
                    partial=replay(phase,delay,"partial",key+"-partial")
                    assert partial["stop"]==2 and partial["return_delay"]==partial["spans_bytes"]==0
                    row["cancel_map_bytes"]=[partial["spans_bytes"],stop["spans_bytes"]]
                    row["guards"]={}
                    for fault in ("reference","data","stop_check","stop_upload","stop_tile","stop_show"):
                        bad=run(fault)
                        assert bad["show"]==-1
                        row["guards"][fault]=bad["destinations"]
                    dirty=folder/f"port-{lead}-stop_upload"/"hidden.bin"
                    local=work/f"cold{lead}"
                    if recover:
                        cold[lead]=recover(lead,row,dirty,local)
                    else:
                        cold[lead]=cold_restore(a.mesen,a.legacy_client_trace,a.legacy_packets,dirty,local)
                    shutil.copytree(local,out/f"cold{lead}")
                trials.append(row)
    paths=[*board,RTL,BENCH,include,SOURCE,Path(__file__),ROOT/"tools/measure_nes_port1165.py",
           ROOT/"tools/probe_nes_planner285.py",ROOT/"tools/probe_nes_arm264.py"]
    result=dict(scope=__doc__,arm=ar,provenance={p.name:sha(p) for p in paths},rom_sha256=sha(a.rom),
                budget=RELEASE_CLOCKS,plan_clocks=plan_clocks,spi_hz=SPI_HZ,stream_bytes=len(burst),
                trials=trials,cold_restore=cold,
                limits=["Mesen gameplay, collector, Cortex-M4 and bus traces run sequentially",
                        "prior display commits and start/STOP/display ACK sideband are diagnostic inputs",
                        "SPI byte-strobe cost without command framing, CPU ROM competitor is modeled",
                        "overlap and serial start at E9, planner starts before diagnostic begin285",
                        "ARM instruction count at CPI 1 is a sensitivity only, not elapsed device time",
                        "legacy full refresh is the archived MMC643 reset path, no deployed switch"])
    if early:
        return result
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    sub=p.add_subparsers(dest="stage",required=True)
    for mode,keys in (("arm",("inputs","wire")),("bus",("arm","board","bin","rom","mesen",
                                                         "legacy-client-trace","legacy-packets"))):
        q=sub.add_parser(mode)
        for key in keys:
            q.add_argument("--"+key,type=Path,required=True)
    args=p.parse_args()
    (arm_run if args.stage=="arm" else measure)(args)
