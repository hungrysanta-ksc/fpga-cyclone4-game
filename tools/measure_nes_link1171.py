# SPDX-License-Identifier: MIT
"""Two warm display transactions on one running SNES and one output RTL instance."""
import argparse
import json
import math
import os
import shutil
import tempfile
import subprocess
import struct
from pathlib import Path
from types import SimpleNamespace

import measure_nes_pair1170 as pair
import measure_nes_live1166 as live
import measure_nes_port1165 as snes
from measure_nes_live1166 import ROOT, master, sha, m4, HOST_HZ, MASTER_HZ, run_process
from measure_nes_dma1162 import FRAME_CLOCKS as FRAME

TB=ROOT/"tests/nes-functional"
LUA=TB/"link1171.lua"
SIDE=ROOT/"tools/nes_side1171.c"
REF=ROOT/"analysis/nes-pair1170.json"


def inputs(a):
    a.out.mkdir()
    build=a.out/"pack"
    build.mkdir()
    m4.build(build,extension=SIDE,roots=("pack1171",))
    cpu=m4.Planner(build/"planner.elf",None)
    ref=json.loads(REF.read_bytes())
    material={g:(a.inputs/f"frame{g}.metadata").read_bytes() for g in range(954,958)}
    packets={}
    for _,_,encoded,_ in map(json.loads,a.legacy_packets.read_text().splitlines()):
        b=bytes.fromhex(encoded)
        g=int.from_bytes(b[8:10],"little")
        if g in (956,957) and (b[:2]==bytes([9,4]) or (b[:2]==bytes([2,5]) and b[10:12]==bytes(2))):
            packets.setdefault(g,[]).append(b)
    result=[]
    for g in (956,957):
        prior=g==956
        src=a.pair/str(g)/"arm"
        hist=ref["first" if prior else "second"]
        for name in ("plan","burst"):
            assert sha(src/(name+".bin"))==hist["arm"][name]
        old,new=material[g-2][2048:3584],material[g][2048:3584]
        assert (src/f"page{g}.bin").read_bytes()==new
        oracle=live.independent_reference(old,new)
        oracle=struct.pack("<4H",37,g-2,g,8 if prior else 32768+24)+oracle[8:]
        burst=(src/"burst.bin").read_bytes()
        assert burst.endswith(oracle)
        wd=a.out/str(g)
        wd.mkdir()
        tiles,reads=live.tile_plan(wd,(src/"plan.bin").read_bytes(),a.rom,g)
        chunks=snes.PRIOR_CHUNKS if prior else snes.CHUNKS
        data=[tiles[:16],tiles[16:64],oracle*2]
        at=64
        for _,n,_ in chunks[3:]:
            data.append(tiles[at:at+n])
            at+=n
        assert at==len(tiles)
        heads=[struct.pack("<4HI",kind*256+1,n,off,g,(1693 if prior else 1701)+j)
               for j,(kind,n,off) in enumerate(chunks)]
        x,y=material[g-1][4096:6273],material[g][4096:6273]
        args=[0x20028000,0x20029000,0x2002a000,g-906]
        cpu.uc.mem_write(args[2],y)
        for k in (0,511,624,1055,1077,2176):
            bad=bytearray(x)
            bad[k]^=1
            cpu.uc.mem_write(args[1],bytes(bad))
            assert cpu.call("pack1171",args)==0
        cpu.uc.mem_write(args[1],x)
        begin=cpu.instructions
        assert cpu.call("pack1171",args)==1
        ins=cpu.instructions-begin
        side=bytes(cpu.uc.mem_read(args[0],137))
        assert [len(b) for b in packets[g]]==[132,37]
        assert side==b"".join(b[16:] for b in packets[g])
        print("pack",g,ins,reads,flush=True)
        result.append(SimpleNamespace(g=g,old=old,new=new,side=side,ins=ins,data=data,heads=heads,
                    oam=y[512:1056],pal=y[:512],before=x[512:1056],burst=burst,reads=reads,wd=wd))
    return ref,result


def schedule(ref,frames,lead,enabled):
    irq=ref["irq"]
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    result=[]
    for i,f in enumerate(frames):
        t=ref["timing"][str(lead)]["input957"] if i else ref["first"]["timing"]
        # Insert two real packet lengths including 16B headers and 4B framing
        # after the final group. No overlap with ARM generation or input SPI.
        cursor=t["spi"][-3][1]
        cost=0
        if enabled:
            cost=master(f.ins*3)+master(136*256)+master(41*256)+2*service
        spi=t["spi"][:-3]
        if enabled:
            cursor+=master(f.ins*3)
            for op,size in (("OAM",136),("scroll",41)):
                end=cursor+master(size*256)
                spi.append([op,cursor,end])
                cursor=end+service
        side=cursor
        for op,begin,end in t["spi"][-3:-1]:
            spi.append([op,begin+cost,end+cost])
        staged=t["staged"]+cost
        prefix=max(0,staged)+master(4*256)+service
        spi.append(['approve',max(0,staged),prefix-service])
        result.append(dict(start=prefix+i*FRAME,side=side+i*FRAME,extra=cost,staged=staged,
                           spi=spi,instructions=f.ins if enabled else 0))
    return result


def run_cpu(a,frames,lead,timing,enabled,out,fault="ok"):
    out.mkdir()
    rom=None
    labels=[]
    for i,f in enumerate(frames):
        binary,size,lab=snes.rom(True,True,prior=i==0,linked=True,side=f.side if enabled else None,
                                 gate_seal=getattr(a,"gate1178",False),span1180=getattr(a,"span1180",False),
                                 dma_cut=getattr(a,"dma_cut",None))
        assert size<4096
        if i==0:rom=binary
        else:rom[4096:4096+size]=binary[:size]
        labels.append(lab)
    constants=dict(REF=labels[0]["reference"],PERIOD=FRAME,LEAD=lead*1364,
                   MAP=[master(13335),master(13335)],ADDR=[0x8800,0xc800],FAULT=fault,
                   CHECK=[l.get("side_checked",0) for l in labels],
                   TARGETS=[snes.PRIOR_TARGETS,snes.TARGETS],
                   PAL=frames[0].pal,BEFORE=frames[0].before,
                   APPROVAL=[t.get("approval",0) for t in timing],
                   START=[t["start"] for t in timing],SIDE_AT=[t["side"] for t in timing])
    for key in ("old","new","side","oam","data","heads"):
        constants[key.upper()]=[getattr(f,key) for f in frames]
    def literal(value):
        if isinstance(value,(tuple,list)):return "{"+",".join(map(literal,value))+"}"
        return json.dumps(value.hex() if isinstance(value,bytes) else value)
    with tempfile.TemporaryDirectory(prefix="snes1171-") as tmp:
        work=Path(tmp)
        constants["BASE"]=work.as_posix()+"/"
        (work/"pilot.sfc").write_bytes(rom)
        (work/"test.lua").write_text("".join(f"local {k}={literal(v)}\n" for k,v in constants.items())+
                                     LUA.read_text(),encoding="utf8")
        try:
            with (out/"mesen.log").open("wb") as log:
                proc=subprocess.run([str(a.mesen),"--testRunner",str(work/"test.lua"),str(work/"pilot.sfc"),
                     "--timeout=20","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                     "--debug.scriptWindow.allowIoOsAccess=true"],cwd=work,stdout=log,stderr=subprocess.STDOUT,
                     timeout=40,creationflags=subprocess.CREATE_NO_WINDOW,
                     env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        finally:shutil.copytree(work,out,dirs_exist_ok=True)
    assert proc.returncode==0 and (out/"timing.txt").exists(),out
    rows=[]
    for i,line in enumerate((out/"timing.txt").read_text().splitlines()):
        row=dict(zip("side_rx checked map_return oam_dma show line ack opened".split(),map(int,line.split(",")),strict=True))
        for k in ("side_rx","checked","map_return","oam_dma","show","ack"):
            if row[k]!=-1:row[k]-=i*FRAME
        row["period"]=1+(row["show"]-lead*1364)//FRAME if row["show"]>=0 else 0
        rows.append(row)
    assert len(rows)==2
    print(lead,enabled,fault,rows,flush=True)
    return rows
def bench(a,work):
    text=live.BENCH.read_text()
    head=text[:text.index(" task automatic drain;")]
    head=head[:head.index(" `ifdef PRIOR1170")]+"""
 reg [15:0] GEN=956;
 reg retire=0;
 localparam integer HALF=132,SEED=1693;
 wire [31:0] WINDOWS=GEN==956?8:4, TILE_COUNT=GEN==956?12:13;
 wire [31:0] TILE_BYTES=GEN==956?320:352;
 """+head[head.index(" reg [7:0] oracle"):]
    head=head.replace("live1166.svh","link1171.svh").replace(".retire_commit(1'b0)",".retire_commit(retire)")
    head=head.replace("if(begin_cap)begin","if(retire)started_capture<=0;\n   if(begin_cap)begin")
    head=head.replace("if(release_frame)begin","if(release_frame&&!stop)begin")
    task=text[text.index(" task automatic replay_bus;"):].split(" endtask")[0]+" endtask\n"
    task=task.replace('"host.txt"','$sformatf("host%0d.txt",GEN)').replace("2*HALF","map_length")
    task=task.replace("if(host_cycle-produce_at!=at||(!ready","if(stop)wait(!stop);\n   if(host_cycle-produce_at!=at||(!ready")
    plans=text.split(" initial begin:send_plans")[1].split(" initial begin\n")[0]
    plans=plans.replace('"plans.txt"','$sformatf("plans%0d.txt",GEN)')
    driver=(TB/"link1171.svh").read_text().split("// DRIVER\n")
    (work/"link1171.svh").write_text(driver[0])
    (work/live.BENCH.name).write_text(head+task+" task automatic send_plans;"+plans.rstrip()[:-3]+" endtask\n"+driver[1])
    code=live.RTL.read_text()
    code=code.split(" #(")[0]+"(\n input wire compact,\n"+code[code.index(" input wire clk"):]
    code=code.replace(" reg active", """ wire [31:0] VALUES=compact?8:38, RUNS=compact?8:24;
 wire [31:0] PAIRS=8+4*VALUES, HALF=8+2*(RUNS+VALUES);
 reg active""")
    (work/live.RTL.name).write_text(code)
    board=[a.board/(m+".sv") for m in live.MODULES]
    for p in board:shutil.copyfile(p,work/p.name)
    bulk=work/"nes_tile_bulk206.sv"
    shared=live.share(bulk.read_text())
    shared=shared.replace("sgen,sslot,slength}", "sgen,sslot,sending?slength:{5'd0,plan_kind==1}}")
    bulk.write_text(shared.replace("map_begin && state==CHECK",
                                  "map_begin && word_valid && wend && wkind && wlength[0] && state==CHECK"))
    return [p.name for p in (*board,live.RTL,live.BENCH)]


def rtl(a,frames,cases,origin=-50000,adapter=None):
    with tempfile.TemporaryDirectory(prefix="link1171-") as tmp:
        work=Path(tmp)
        names=bench(a,work)
        if adapter:
            names=adapter(work,names,frames)
        def sim(tool,args,name):
            return run_process(a.bin/(tool+".exe"),args,work,a.out/(name+".log"))
        sim("vlib",["work"],"vlib")
        sim("vlog",["-sv","+define+LIVE1166",*names],"vlog")
        for f in frames:
            shutil.copyfile(f.wd/"chr.hex",work/"chr.hex")
            shutil.copyfile(f.wd/"plans.txt",work/f"plans{f.g}.txt")
            live.dump(work/f"burst{f.g}.hex",f.burst)
        for key,case in cases.items():
            rows,ts,lead=case["cpu"],case["timing"],case["lead"]
            access=(a.out/key/"access.txt").read_text().splitlines()
            axis=[]
            def host(k):return math.ceil((k-origin)*HOST_HZ/MASTER_HZ)
            for i,f in enumerate(frames):
                offset=i*FRAME
                t=ts[i]
                spi={op:end for op,begin,end in t["spi"]}
                count=137 if adapter or "OAM" in spi else 0
                first=host(offset) if adapter else host(offset+spi["changes"])-256*len(f.burst)
                stage=host(t["start"])
                axis.append([count,first,stage,host(rows[i]["show"]+offset),host(rows[i]["ack"]+offset)])
                side=[]
                if adapter:
                    side.extend(f"{host(t['side'])-(len(f.side)-1-j)} {v:x}" for j,v in enumerate(f.side))
                for op,buf in (() if adapter else (("OAM",f.side[:116]),("scroll",f.side[116:]))):
                    if count:
                        side.extend(f"{host(offset+spi[op])-(len(buf)-1-j)*256} {v:x}" for j,v in enumerate(buf))
                bus=[]
                for line in access:
                    tick,addr,v,w=line.split()
                    if (int(tick)>rows[0]["ack"])!=bool(i):continue
                    when=host(int(tick))
                    if int(addr,16)>=0x401800:side.append(f"{when} {v}")
                    else:bus.append(f"{when-stage} {addr} {v} {w}")
                assert len(side)==count*2
                for name,values in (("side",side),("host",bus)):
                    (work/f"{name}{f.g}.txt").write_text("".join(v+"\n" for v in values))
            (work/"axis.txt").write_text("".join(" ".join(map(str,l))+"\n" for l in axis))
            log=sim("vsim",["-c","map_aperture1164_tb",f"-gPHASE_PS={3500 if lead==6 else 0}",
                    "-do","onerror {quit -code 1}; run -all; quit -f"],key)
            assert "PASS LINK1171" in log,key
            results=[]
            for line in log.splitlines():
                if line.startswith("# LINK "):
                    r=dict((k,int(v)) for k,v in (x.split("=") for x in line.split()[2:]))
                    r["release"]=origin+master(r["returned"])-len(results)*FRAME
                    r["margin"]=live.RELEASE_CLOCKS-r["release"]
                    results.append(r)
            assert [r["gen"] for r in results]==[956,957]
            print(key,results,flush=True)
            case["rtl"]=results
            if count:
                case["cancel_map_bytes"]=[]
                for mode in (2,1):
                    log=sim("vsim",["-c","map_aperture1164_tb",f"-gPHASE_PS={3500 if lead==6 else 0}",
                            f"-gSTOP_CASE={mode}","-do","onerror {quit -code 1}; run -all; quit -f"],key+f"-stop{mode}")
                    marker="# PASS ABORT1171 bytes="
                    case["cancel_map_bytes"].append(int(log.split(marker)[1].split()[0]))
                assert case["cancel_map_bytes"]==[0,16]
            (a.out/(key+".json")).write_text(json.dumps(case))



if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin","mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    a.out=a.out.resolve()
    ref,frames=inputs(a)
    cases={}
    for enabled in (True,False):
        for lead in (6,24):
            ts=schedule(ref,frames,lead,enabled)
            key=f"{lead}-{int(enabled)}"
            cpu=run_cpu(a,frames,lead,ts,enabled,a.out/f"{lead}-{int(enabled)}")
            cases[key]=dict(cpu=cpu,timing=ts,lead=lead)
            cases[key]["guards"]={}
            if enabled:
                for fault in ("side","data","reference","stop"):
                    bad=run_cpu(a,frames,lead,ts,enabled,a.out/(key+"-"+fault),fault)
                    assert bad[0]==cpu[0] and bad[1]["show"]==-1
                    assert bad[1]["opened"]==int(fault=="stop")
                    cases[key]["guards"]["stop_upload" if fault=="stop" else fault]=bad[1]["opened"]
    rtl(a,frames,cases)
