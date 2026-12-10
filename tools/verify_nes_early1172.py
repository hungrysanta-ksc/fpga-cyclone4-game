# SPDX-License-Identifier: MIT
"""Replay early SPI against the live collector, counting each M4 interlock."""
import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import measure_nes_early1172 as early
from measure_nes_early1172 import pair, link, collector, FRAME, TB, ROOT, sha, master

GUARD=TB/"early1172.svh"
BASE=ROOT/"analysis/nes-link1171.json"

def decorate(work,source,frames,stimulus):
    # Diagnostic RX0 transports fine X in the unused top bit of three
    # map words. It cannot change the low 15 cell bits or packet length.
    rtl=work/"nes_row_spi1169.sv"
    s=rtl.read_text()
    assert s.count("wire [15:0] word_q={1'b0,map_q};")==1
    s=s.replace("input wire clk, reset,","input wire [2:0] fine_x,input wire clk, reset,")
    s=s.replace("wire [15:0] word_q={1'b0,map_q};","""reg [2:0] initial_fine;
 always @(posedge clk)if(commit && y==0)initial_fine<=fine_x;
 wire [15:0] word_q={issued==0 && offset<6 ? initial_fine[offset[2:1]] : 1'b0,map_q};""")
    rtl.write_text(s)
    bfm=work/"geometry230_tb.sv"
    s=bfm.read_text().replace("nes_row_spi1169 port(","nes_row_spi1169 port(.fine_x(frame.raster.line_fine),")
    s=s.replace("wire invalid=(errors!=0);",source.read_text()+"\nwire invalid=mismatch||(errors!=0);")
    guard="if(!geometry_valid || poison || retired!=26"
    assert s.count(guard)==1
    s=s.replace(guard,'''if($test$plusargs("CORRUPT") && i==1)begin
   if(!geometry_valid || !mismatch || !poison || retired!=26 || checked_rows!=448)
    $fatal(1,"invalid late veto");
   $display("PASS VETO1172");$finish;
  end
  '''+guard)
    bfm.write_text(s)
    values=[(x<<10)|y for f in frames for x,y in f.scroll]
    (work/"scroll.hex").write_text("".join(f"{v:05x}\n" for v in values))
    (work/"palette.hex").write_bytes((stimulus/"frame955.palette").read_bytes())


def decode(observed,frames):
    for idx,f in enumerate(frames):
        b=bytearray.fromhex(observed[idx*26])
        fine=sum((b[5+2*j]>>7)<<j for j in range(3))
        assert (b[3]&63)*8+fine==f.scroll[0][0]
        for j in range(3):b[5+2*j]&=127
        observed[idx*26]=b.hex()


def verify(a,backend=None):
    a.out.mkdir()
    a.early1172=early.SOURCE
    ref=json.loads(link.REF.read_bytes())
    base=json.loads(BASE.read_bytes())
    arm=(backend or pair).init(a,a.out/"arm")
    frames=[]
    for g in (956,957):
        src=a.pair/str(g)/"arm"
        meta=(a.inputs/f"frame{g}.metadata").read_bytes()
        patch=meta[4608:4720]+(g-906).to_bytes(4,"little")+meta[5152:5173]
        frames.append(SimpleNamespace(g=g,side=patch,ins=base["phases"]["6"]["timing"][g-956]["instructions"],
                                     burst=(src/"burst.bin").read_bytes()))
    result=dict(scope=__doc__,cpi=3,frame=FRAME,budget=link.live.RELEASE_CLOCKS,
                limits=["Diagnostic trace coupling, no product firmware or physical timing claim.",
                        "Two 70-byte RX slots, autonomous full duplex and 128 host clocks of service per launch modeled.",
                        "Metadata retention comparison charged as 1171. Scroll suffix provisional until row 223.",
                        "Same fixture scope as 1171, non-map retry packets from legacy client."],
                phases={})
    if not backend:first=early.generate(a,arm,frames[0],a.capture)
    held=pair.snapshot(arm)
    for k in ("first","second"):ref[k]["trials"]=[]
    for lead in ("6","24"):
        pair.restore(arm,held)
        case=json.loads((a.link/(lead+".json")).read_bytes())
        phase=ref["timing"][lead]
        if not backend:jobs=first
        prior=arm.prior
        delay=0
        axis=[]
        for i,f in enumerate(frames):
            if backend:
                jobs,t=backend.measure(a,arm,f,a.second if i else a.capture,prior,ref["irq"],delay)
            else:
                if i:jobs=early.generate(a,arm,f,a.second)
                t=early.schedule(jobs,prior,ref["irq"],delay,f,2)
            if i:pending=pair.snapshot(arm)
            cpu=case["cpu"][i]
            rtl=case["rtl"][i]
            observed=case["timing"][i]
            assert observed["spi"][19:]==t["spi"][19:] and t["start"]==observed["start"]
            assert rtl["margin"]>=0 and rtl["gen"]==f.g and rtl["rom"]==[128,144][i]
            assert cpu["map_return"]<=rtl["release"]<cpu["show"]<cpu["ack"]
            assert cpu["checked"]<0 and cpu["period"]==1 and cpu["line"]<=246
            assert rtl["core"] and rtl["side"]==137 and rtl["tile"]==[320,352][i]
            k=("first","second")[i]
            rec=dict(lead=int(lead),prefix=t["start"]-i*FRAME,collector_clocks=rtl["release"],
                     display_clocks=cpu["show"],ack_clocks=cpu["ack"])
            ref[k]["trials"].append(rec)
            timeline=ref[k]["timing"] if not i else phase["input957"]
            timeline["spi"]=t["spi"]
            status=getattr(backend,"ack_bus",pair.ack_bus)(arm,dict(rec,ack_clocks=cpu["ack"]+master(rtl["drain"]+4)),ref["irq"],f.g)
            phase["ack"+str(f.g)]=status
            axis.extend([op,start+i*FRAME,end+i*FRAME] for op,start,end in t["spi"]+status["spi"])
            t["checked_ack"]=status["checked"]
            t["rearmed"]=status["rearmed"]
            if not hasattr(backend,"ack_bus"):t["spi"]=t["spi"][19:]
            if not backend:
                t["sensitivity"]={str(cost):early.schedule(jobs,prior,ref["irq"],delay,f,2,cost)["staged"]
                              for cost in (256,512,1024)}
                t["one_buffer"]=early.schedule(jobs,prior,ref["irq"],delay,f,1)["staged"]
            case["timing"][i]=t
            prior=pair.reply(arm,f.g)
            delay=max(0,status["rearmed"]-phase["first_commit957"])
        assert all(u[2]<=v[1] for u,v in zip(axis,axis[1:]))
        case["busy"]=sum(end-start for op,start,end in axis)
        case["gap"]=FRAME+case["cpu"][1]["show"]-case["cpu"][0]["show"]
        case["saved_ack"]=base["phases"][lead]["cpu"][1]["ack"]-case["cpu"][1]["ack"]
        assert case["guards"]==dict(stop_upload=1,reference=0,data=0,side=0)
        with tempfile.TemporaryDirectory(prefix="retry1172-") as tmp:
            cold=pair.recovery(a,arm,pending,int(lead),case,a.link/(lead+"-stop")/"hidden.bin",Path(tmp)/"retry")
            case["recovery"]={k:cold[k] for k in ("final_status","source_generations","retry_maps","map_coverage")}
            assert json.loads(json.dumps(case["recovery"]))==base["phases"][lead]["recovery"],case["recovery"]
        result["phases"][lead]=case
        print("checked",lead,case["gap"],case["saved_ack"],flush=True)
    out=a.out/"collector"
    adapter=SimpleNamespace(setup=lambda w:decorate(w,GUARD,frames,a.stimulus),
                            decode=lambda data:decode(data,frames))
    result["collector"]=collector.run(SimpleNamespace(pair=a.pair,stimulus=a.stimulus,out=out,bin=a.bin),ref,adapter)
    result["late_veto"]=True
    result["files"]={p.name:sha(p) for p in (Path(__file__),Path(early.__file__),early.SOURCE,GUARD,
            Path(link.__file__),Path(collector.__file__),Path(pair.__file__),Path(pair.rows.__file__),
            pair.SOURCE,pair.rows.SOURCE,Path(pair.m4.__file__),BASE,link.REF,link.SIDE,link.LUA,
            TB/"link1171.svh",a.link/"arm/planner.elf")}
    if backend:backend.finalize(a,result)
    (a.out/"result.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","link","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin",
              "mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    verify(p.parse_args())
