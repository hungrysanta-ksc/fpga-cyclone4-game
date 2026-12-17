# SPDX-License-Identifier: MIT
"""Warm FPGA page and request generation, with speculative tile issue and a late seal."""
import json
import shutil
import struct
import tempfile
from pathlib import Path

import run_nes_side1177 as obj
import measure_nes_side1177 as side
from measure_nes_side1177 import pair,ROOT,TB,FRAME,live,sha,master,HOST_HZ,MASTER_HZ
import measure_nes_link1171 as link
import measure_nes_direct1176 as direct

RTL=ROOT/"src/nes/rtl/nes_bg1178.sv"
BENCH=TB/"bg1178.sv"
BASE=ROOT/"analysis/nes-side1177.json"


def build(a,frames,seed):
    slots=list(struct.unpack_from("<1024H",seed))
    n=slots.index(65535)
    assert n==132 and slots[0]==65534 and seed[3182]==0 and max(slots[1:n])<8192
    resident=[int.from_bytes(seed[k:k+128],"little") for k in (2560,2704)]
    with (a.out/"bg-seed.txt").open("w") as out:
        print(n-1,file=out)
        for i in range(1,n):
            v=slots[i]|sum(((r>>i)&1)<<(13+b) for b,r in enumerate(resident))
            print(f"{v:x}",file=out)
        for w in struct.unpack_from("<2048H",(a.inputs/"frame955.metadata").read_bytes()):
            print(f"{w:x}",file=out)
    stats={}
    for g,path in ((956,a.capture),(957,a.second)):
        rows,seal=pair.rows.capture(path/"rows1167.txt")
        events=[r for r in rows if r["cells"]]
        assert len(events)==29
        stats[str(g)]=dict(last=events[-1]["t"]-seal)
        with (a.out/f"rows{g}.txt").open("w") as out:
            for k,r in enumerate(events):
                assert r["group"]==k and len(r["cells"])==33 and 0<=r["column"]<64
                gap=(events[k+1]["t"] if k<28 else seal)-r["t"]
                print(k,r["column"],gap*HOST_HZ//MASTER_HZ,*(f"{v:x}" for v in r["cells"]),file=out)
    with tempfile.TemporaryDirectory(prefix="bg1178-") as temp:
        wd=Path(temp)
        for p in (RTL,BENCH,a.out/"bg-seed.txt",a.out/"rows956.txt",a.out/"rows957.txt"):
            shutil.copyfile(p,wd/p.name)
        for cmd,args in [("vlib",["work"]),("vlog",["-sv",RTL.name,BENCH.name]),
                         ("vsim",["-c","bg1178","-do","onerror {quit -code 1}; run -all; quit -f"])]:
            log=live.run_process(a.bin/(cmd+".exe"),args,wd,a.out/("bg-"+cmd+".log"))
        assert "PASS BG1178 guards=7" in log
        for f in frames:
            rows=[]
            plans=[]
            for line in log.split("BEGIN PAIR")[1].splitlines():
                p=line.split()
                if len(p)<3 or p[0]!="#" or p[2]!=str(f.g):continue
                if p[1]=="BG":plans.append(f"0,{p[3]},{p[4]},255")
                if p[1]=="ROW":rows.append(list(map(int,p[3:])))
            assert [r[0] for r in rows]==list(range(29))
            page=b"".join(struct.pack("<H",int(v,16)) for v in (wd/f"page{f.g}.hex").read_text().splitlines())
            assert page==(a.inputs/f"frame{f.g}.metadata").read_bytes()[:4096]
            f.new=page[2048:3584]
            source=f.wd/"plans.txt"
            lines=source.read_text().splitlines()
            assert len(plans)==3 and plans==lines[1:4],(plans,lines[:4])
            source.write_text("\n".join(lines[:1]+plans+lines[4:])+"\n")
            k=stats[str(f.g)]
            k.update(ticks=sum(r[1] for r in rows),peak=max(r[1] for r in rows),
                     slack=min(r[2]-r[1] for r in rows),tail=rows[-1][1],plans=plans,
                     ready=k["last"]+master(rows[-1][1]+2))
            assert k["slack"]>=2 and k["ready"]<0
            print("BG",f.g,k,flush=True)
    return stats


def run(a):
    seed=side.prepare(a)
    out=a.out
    a.out=out/"trace"
    _,frames=link.inputs(a)
    a.out=out
    stats=obj.produce(a,frames)
    bg=build(a,frames,seed)
    ref=json.loads(BASE.read_bytes())
    a.gate1178=True
    cases={}
    for lead in (6,24):
        base=ref["cases"]["side"+str(lead)]
        for mode in ("early","sealed"):
            key=mode+str(lead)
            ts=[dict(start=i*FRAME+(bg[str(f.g)]["ready"] if mode=="early" else 0),
                     side=i*FRAME+stats[str(f.g)]["ready"],spi=[]) for i,f in enumerate(frames)]
            cpu=link.run_cpu(a,frames,lead,ts,True,out/key)
            assert cpu[0]["ack"]<FRAME-304511
            case=cases[key]=dict(cpu=cpu,timing=ts,lead=lead,guards={})
            if mode=="early":
                for fault in ("side","data","reference","stop","veto"):
                    bad=link.run_cpu(a,frames,lead,ts,True,out/(key+"-"+fault),fault)
                    assert bad[0]==cpu[0] and bad[1]["show"]==-1 and bad[1]["opened"]==int(fault=="stop")
                    if fault=="veto":assert bad[1]["map_return"]==-1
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
            assert 0<t["map_return"]<=r["release"]<t["show"]<t["ack"] and r["margin"]>=0
            assert t["line"]<=246 and t["checked"]<t["oam_dma"]
            assert c["timing"][i]["side"]<=t["side_rx"]+i*FRAME
        assert c["cancel_map_bytes"]==[0,16]
    result=dict(frame=FRAME,producer=stats,bg=bg,host_hz=HOST_HZ,master_hz=MASTER_HZ,
                scope="Trace coupling, independent RAM ports, modeled seal status. Warm seed after 955, fixed HDMA template, target history and zero tile. Deltas vs 1177.",
                hashes={p.name:sha(p) for p in (RTL,BENCH,Path(__file__),Path(side.__file__),Path(direct.__file__),
                        Path(link.__file__),Path(link.snes.__file__),link.LUA,BASE)},cases=cases)
    (out/"bg1178.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    run(side.args())
