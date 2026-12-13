# SPDX-License-Identifier: MIT
"""Collect two continuous frames from PPU stimuli, then close the display trace loop."""
from pathlib import Path
import argparse
import json
import tempfile
import shutil

import run_nes_bg1178 as bg
from run_nes_bg1178 import link,live,TB,ROOT,FRAME,sha,direct

RTL=ROOT/"src/nes/rtl/nes_feed1179.sv"
TEST=TB/"feed1179.svh"
BASE=ROOT/"analysis/nes-bg1178.json"


def stage(a,wd):
    src=ROOT.parent/"probes/nes-counter224/mapfit02"
    mods=[src/("nes_native_"+m+".sv") for m in ("frame201","planes165","compact181","raster181","export203")]
    mods+=[src/"nes_patch_capture181.sv",src/"nes_patch_rows181.sv",bg.RTL,bg.side.RTL,RTL]
    for p in mods+[TEST]:
        shutil.copyfile(p,wd/p.name)
    for name in ("seed.txt","bg-seed.txt"):
        shutil.copyfile(a.seed/name,wd/name)
    (wd/"scroll.txt").write_text((a.inputs/"frame955.metadata").read_bytes()[5152:5173].hex(" "))
    stim=json.loads((a.stimulus/"result.json").read_bytes())
    for g in (956,957):
        rec,=[f for f in stim["frames"] if f["frame"]==g]
        assert sha(a.stimulus/f"frame{g}.hex")==rec["stimulus_sha256"]
        for ext in ("hex","palette"):
            name=f"frame{g}.{ext}"
            shutil.copyfile(a.stimulus/name,wd/name)
    tb=(TB/"geometry230_tb.sv").read_text().split(" always @(posedge clk)begin")[0]
    tb=tb.replace("1ns/1ps","1ns/1fs").replace("always #5 clk","always #23.280424 clk")
    tb=tb.replace(".query_index(query_index),",".query_index(),")
    (wd/"collector.sv").write_text(tb+'`include "feed1179.svh"\nendmodule\n')
    return mods


def simulate(a,wd,key,lead,case,fail=0):
    (wd/"return.txt").write_text("".join(f"{r['release']} {c['ack']}\n" for r,c in zip(case["rtl"],case["cpu"])))
    log=live.run_process(a.bin/"vsim.exe",["-c","geometry230_tb",f"-gPHASE={3500 if lead==6 else 0}",
        f"-gFAIL={fail}","-do","onerror {quit -code 1}; run -all; quit -f"],wd,a.out/(key+".log"))
    if fail:
        assert f"PASS REJECT {fail}" in log
        return
    assert "PASS FEED1179" in log
    frames=[]
    for g in (956,957):
        def rows(kind):
            return [v.split()[3:] for v in log.splitlines() if v.startswith(f"# {kind} {g} ")]
        seq,=rows("FEED")
        k=dict(zip("first line169 obj bg22 bg approved writes epoch".split(),map(int,seq),strict=True))
        print(key,g,k,flush=True)
        assert k["first"]==-304511 and k["bg"]<0 and k["approved"]>0
        data=rows("BYTE")
        assert [int(v[0]) for v in data]==list(range(137))
        side=bytes(int(v[1],16) for v in data)
        plans=["0,"+",".join(v)+",255" for v in rows("BG")]+["1,"+",".join(v) for v in rows("PLAN")]
        page=b"".join(int(v,16).to_bytes(2,"little") for v in (wd/f"page{g}.hex").read_text().splitlines())
        assert page==(a.inputs/f"frame{g}.metadata").read_bytes()[:4096]
        frames.append((k,side,plans,page))
    assert frames[1][0]["epoch"]-frames[0][0]["epoch"]==FRAME
    return frames


def run(a):
    a.out.mkdir()
    base=ROOT/"analysis/nes-feed1179.json" if a.span1180 else BASE
    if a.dma_cut is not None:base=ROOT/"analysis/nes-span1180.json"
    ref=json.loads(base.read_bytes())
    with tempfile.TemporaryDirectory(prefix="feed1179-") as tmp:
        wd=Path(tmp)
        mods=stage(a,wd)
        for exe,args in [("vlib",["work"]),("vlog",["-sv",*(p.name for p in mods),"collector.sv"])]:
            live.run_process(a.bin/(exe+".exe"),args,wd,a.out/(exe+".log"))
        pair=simulate(a,wd,"first6",6,ref["cases"]["early6"])
        if a.smoke:return
        finish(a,wd,ref,mods,pair,base_file=base)


def finish(a,wd,ref,mods,pair,base_file):
    out=a.out
    a.out=out/"trace"
    _,frames=link.inputs(a)
    a.out=out
    a.gate1178=True
    cases={}
    for lead in (6,24):
        key="early"+str(lead)
        base=ref["cases"][key]
        if lead==24:pair=simulate(a,wd,"first24",lead,base)
        timing=[]
        for i,(f,(r,side,plans,page)) in enumerate(zip(frames,pair)):
            assert f.side==side and f.new==page[2048:3584]
            f.side=side
            f.new=page[2048:3584]
            path=f.wd/"plans.txt"
            lines=path.read_text().splitlines()
            assert lines[0]=="2,0,0,0" and lines[1:]==plans
            path.write_text("\n".join(lines[:1]+plans)+"\n")
            # Sampled counters are rounded up, with one more master clock
            # for status observation. The warm seed is outside both frames.
            timing.append(dict(start=i*FRAME+r["bg"]+1,side=i*FRAME+r["obj"]+1,
                               approval=r["approved"]+1,spi=[]))
        cpu=link.run_cpu(a,frames,lead,timing,True,out/key)
        case=cases[key]=dict(cpu=cpu,timing=timing,lead=lead,guards={},capture=[v[0] for v in pair])
        case["gap"]=FRAME+cpu[1]["show"]-cpu[0]["show"]
        case["ack_delta"]=[x["ack"]-b["ack"] for x,b in zip(cpu,base["cpu"])]
        case["gap_delta"]=case["gap"]-base["gap"]
        for fault in ("side","data","reference","stop","veto"):
            bad=link.run_cpu(a,frames,lead,timing,True,out/(key+"-"+fault),fault)
            assert bad[0]==cpu[0] and bad[1]["show"]==-1 and bad[1]["opened"]==int(fault=="stop")
            if fault=="veto":assert bad[1]["map_return"]==-1
            case["guards"][fault]=bad[1]["opened"]
        assert sha(out/(key+"-stop")/"hidden.bin")==ref["retry"][key]["hidden"]
    link.rtl(a,frames,cases,origin=-80000,adapter=direct.adapter)
    for key,c in cases.items():
        for i,(r,t,s) in enumerate(zip(c["rtl"],c["cpu"],c["timing"])):
            assert r["rom"]==[128,144][i] and r["core"]>0 and r["side"]==137
            assert r["map"]==[80,264][i] and r["tile"]==[320,352][i]
            assert s["approval"]<=t["map_return"]<=r["release"]<t["show"]<t["ack"] and r["margin"]>=0
            assert t["period"]==1 and t["line"]<=246 and t["checked"]<t["oam_dma"]
            assert s["side"]<=t["side_rx"]+i*FRAME
        assert c["cancel_map_bytes"]==[0,16]
        c["ack_slack"]=FRAME+c["capture"][1]["first"]-c["cpu"][0]["ack"]
        assert c["ack_slack"]>0
        again=simulate(a,wd,"closed"+str(c["lead"]),c["lead"],c)
        assert [v[0] for v in again]==c["capture"]
        for f,(_,side,plans,page) in zip(frames,again):
            assert side==f.side and page[2048:3584]==f.new
            assert plans==(f.wd/"plans.txt").read_text().splitlines()[1:]
        c["reject"]=[]
        for code,name in enumerate(("late_obj","stop","bad_geometry","wrong_generation"),1):
            simulate(a,wd,key+"-reject"+str(code),c["lead"],c,code)
            c["reject"].append(name)
    hashes={p.name:sha(p) for p in mods+[Path(__file__),TEST,TB/"geometry230_tb.sv",Path(link.__file__),
             link.LUA,base_file,Path(link.snes.__file__),Path(direct.__file__),a.seed/"seed.txt",a.seed/"bg-seed.txt"]}
    report=dict(frame=FRAME,master_hz=live.MASTER_HZ,host_hz=live.HOST_HZ,cases=cases,hashes=hashes,
                scope="Warm collector RAM and producer RTL. Timed traces to Mesen and ROM/consumer RTL, observed release and ACK fed back. No physical bus or whole board.")
    (out/("hybrid1181.json" if a.dma_cut is not None else "span1180.json" if a.span1180 else "feed1179.json")).write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("seed","out","pair","stimulus","inputs","rom","board","bin","mesen","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--dma-cut",type=int,choices=(2,3,4,5,39))
    p.add_argument("--span1180",action="store_true")
    p.add_argument("--smoke",action="store_true")
    run(p.parse_args())
