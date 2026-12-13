# SPDX-License-Identifier: MIT
"""Trace-couple 169-line FPGA OAM and ordered OBJ plans to 1176."""
import json
import shutil
import tempfile
from pathlib import Path

import measure_nes_side1177 as side
from measure_nes_side1177 import RTL,BENCH,ROOT,FRAME,live,sha,master,HOST_HZ,MASTER_HZ
import measure_nes_link1171 as link
import measure_nes_direct1176 as direct


def produce(a,frames):
    with tempfile.TemporaryDirectory(prefix="side1177-") as tmp:
        wd=Path(tmp)
        for f in (RTL,BENCH,a.out/"seed.txt",a.out/"capture956.txt",a.out/"capture957.txt"):
            shutil.copyfile(f,wd/f.name)
        for cmd,args in [("vlib",["work"]),("vlog",["-sv",RTL.name,BENCH.name]),
                         ("vsim",["-c","side1177","-do","onerror {quit -code 1}; run -all; quit -f"])]:
            log=live.run_process(a.bin/(cmd+".exe"),args,wd,a.out/("side-"+cmd+".log"))
        assert "PASS SIDE1177 guards=8" in log
    stats=json.loads((a.out/"counts.json").read_bytes())
    for f in frames:
        b=bytearray()
        plans=[]
        k=stats[str(f.g)]
        for line in log.splitlines():
            parts=line.split()
            if len(parts)<3 or parts[0]!="#" or parts[2]!=str(f.g):continue
            if parts[1]=="BYTE":
                assert int(parts[3])==len(b)
                b.append(int(parts[4],16))
            if parts[1]=="PLAN":plans.append("1,"+",".join(parts[3:]))
            if parts[1]=="SIDE":
                clocks,n,used=map(int,parts[3:])
                assert n==len(plans) and 0<clocks<5333
                # Charge a synchronous record read, the allocation/list
                # cycles, and two more host cycles for READY observation.
                k.update(ticks=clocks,ready=k["at"]+master(clocks+2),plans=n,used=used)
        assert bytes(b)==f.side and len(b)==137 and k["ready"]<0
        f.side=bytes(b)
        source=f.wd/"plans.txt"
        lines=source.read_text().splitlines()
        assert lines[4:]==plans and all(not l.startswith("1,") for l in lines[:4])
        source.write_text("\n".join(lines[:4]+plans)+"\n")
        print("producer",f.g,k,flush=True)
    return stats


def run(a):
    side.prepare(a)
    # link.inputs owns its output directory.
    out=a.out
    a.out=out/"trace"
    _,frames=link.inputs(a)
    a.out=out
    stats=produce(a,frames)
    ref=json.loads((ROOT/"analysis/nes-direct1176.json").read_bytes())
    cases={}
    for lead in (6,24):
        key="side"+str(lead)
        base=ref["cases"]["early"+str(lead)]
        ts=[dict(start=i*FRAME,side=i*FRAME+stats[str(f.g)]["ready"],spi=[])
            for i,f in enumerate(frames)]
        cpu=link.run_cpu(a,frames,lead,ts,True,out/key)
        assert cpu[0]["ack"]<FRAME-304511
        case=cases[key]=dict(cpu=cpu,timing=ts,lead=lead,guards={})
        for fault in ("side","data","reference","stop"):
            bad=link.run_cpu(a,frames,lead,ts,True,out/(key+"-"+fault),fault)
            assert bad[0]==cpu[0] and bad[1]["show"]==-1 and bad[1]["opened"]==int(fault=="stop")
            case["guards"][fault]=bad[1]["opened"]
        case["gap"]=FRAME+cpu[1]["show"]-cpu[0]["show"]
        case["ack_delta"]=[x["ack"]-b["ack"] for x,b in zip(cpu,base["cpu"])]
        case["gap_delta"]=case["gap"]-base["gap"]
        print(key,case["gap_delta"],case["ack_delta"],flush=True)
    link.rtl(a,frames,cases,origin=-80000,adapter=direct.adapter)
    for k,c in cases.items():
        for i,(r,t) in enumerate(zip(c["rtl"],c["cpu"])):
            assert r["rom"]==[128,144][i] and r["core"]>0 and r["side"]==137
            assert r["map"]==[80,264][i] and r["tile"]==[320,352][i]
            assert t["map_return"]<=r["release"]<t["show"]<t["ack"] and r["margin"]>=0
            assert t["line"]<=246 and t["checked"]<t["oam_dma"]
            assert c["timing"][i]["side"]<=t["side_rx"]+i*FRAME
        assert c["cancel_map_bytes"]==[0,16]
    result=dict(frame=FRAME,producer=stats,host_hz=HOST_HZ,master_hz=MASTER_HZ,
                scope="Trace-coupled records and ACK sequence, not whole-board timing. Seed at 955, previous HDMA template. Frozen BG plan and pages. Deltas vs early 1176.",
                hashes={p.name:sha(p) for p in (RTL,BENCH,Path(__file__),Path(side.__file__),Path(direct.__file__),Path(link.__file__),ROOT/"analysis/nes-direct1176.json")},cases=cases)
    (out/"side1177.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    run(side.args())
