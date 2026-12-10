# SPDX-License-Identifier: MIT
"""Feed two retained-output receipts back into the 1170 M4 and capture RAM."""
import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

import measure_nes_link1171 as link
import measure_nes_pair1170 as pair
import verify_nes_pair1170 as collector
from measure_nes_link1171 import FRAME, TB, SIDE, REF, LUA, sha, live, master


def run(a):
    a.out.mkdir()
    ref=json.loads(REF.read_bytes())
    irq=ref["irq"]
    arm=pair.init(a,a.out/"arm")
    issued=pair.issue(a,arm,956,a.capture)
    held=pair.snapshot(arm)
    result=dict(scope=__doc__,frame=FRAME,cpi=3,budget=live.RELEASE_CLOCKS,
                irq=irq,phases={},controls={},files={},limits=[
        "One Mesen reset and one Questa reset per pair, trace coupled on a common clock.",
        "Side bytes from video metadata and recorded packets. Testbench ingress, expected bytes in test ROM.",
        "Retained 955 palette and OAM baseline. Right map and tiles only, no raw CHR update or full pixel proof.",
        "Modeled ROM competitor, IRQ and E0 response. No full firmware, physical SPI or STA.",
        "Full map retry uses 957/958 pages and legacy 905/906 non-map packets."])
    result["clock_hz"]=link.MASTER_HZ
    result["units"]="SNES master clocks from local seal except start and side from 956 seal, returned/ready/drain in host ticks"
    result["payload"]=dict(palette=0,palette_verified=512,oam=112,serial=4,scroll=21,framing=40,
                           spi_clocks=master(136*256)+master(41*256))
    for name in ("first","second"):
        ref[name]["trials"]=[]
    for lead in ("6","24"):
        case=json.loads((a.link/(lead+"-1.json")).read_bytes())
        base=json.loads((a.link/(lead+"-0.json")).read_bytes())
        result["controls"][lead]=dict(cpu=base["cpu"],rtl=base["rtl"])
        pair.restore(arm,held)
        phase=ref["timing"][lead]
        jobs=issued
        axis=[]
        delay=0
        previous=arm.prior
        for i,k in enumerate(("first","second")):
            g=956+i
            if i:
                jobs=pair.issue(a,arm,g,a.second)
                pending=pair.snapshot(arm)
            source=a.pair/str(g)/"arm"
            assert jobs[1]==(source/"burst.bin").read_bytes()
            assert jobs[2]==(source/"plan.bin").read_bytes()
            t=pair.timeline(jobs,previous,irq,delay)
            out=case["rtl"][i]
            cpu=case["cpu"][i]
            timing=case["timing"][i]
            assert out["gen"]==g and out["margin"]>=0 and out["core"]>0
            assert out["rom"]==[128,144][i] and out["side"]==137
            assert cpu["checked"]<timing["start"]-i*FRAME and cpu["line"]<=246
            assert cpu["map_return"]<=out["release"]<cpu["show"]<cpu["ack"]
            assert cpu["checked"]<cpu["oam_dma"]<cpu["show"]
            assert t["staged"]+timing["extra"]==timing["staged"]
            assert t["spi"][-3][1]+master(3*timing["instructions"])==timing["spi"][26][1]
            # Update input requests if a late 956 receipt moved the first read.
            timeline=ref["first"]["timing"] if not i else phase["input957"]
            timeline["spi"]=t["spi"][:26]+timing["spi"][26:]
            r=dict(lead=int(lead),prefix=timing["start"]-i*FRAME,ack_clocks=cpu["ack"],
                   display_clocks=cpu["show"],collector_clocks=out["release"])
            ref[k]["trials"].append(r)
            # A positive E0 cannot be sampled until the ROM reader drains.
            status=pair.ack_bus(arm,dict(r,ack_clocks=cpu["ack"]+master(out["drain"]+4)),irq,g)
            phase["ack"+str(g)]=status
            previous=pair.reply(arm,g)
            if not i:delay=max(0,status["rearmed"]-phase["first_commit957"])
            axis.extend([op,start+i*FRAME,end+i*FRAME] for op,start,end in timeline["spi"]+status["spi"])
            timing.update(checked_ack=status["checked"],rearmed=status["rearmed"],first_row_delay=t["ack_delay"],
                          poll_count=len(status["spi"])-2,first_read=t["spi"][0][1])
            timing["approval_from_seal"]=timing["start"]-i*FRAME
            timing["side_from_seal"]=timing["side"]-i*FRAME
            timing["output_spi"]=timing["spi"][26:]
            del timing["spi"]
        assert all(r[2]<=s[1] for r,s in zip(axis,axis[1:]))
        case["busy"]=sum(e-s for _,s,e in axis)
        case["gap"]=FRAME+case["cpu"][1]["show"]-case["cpu"][0]["show"]
        assert case["guards"]==dict(stop_upload=1,reference=0,data=0,side=0)
        with tempfile.TemporaryDirectory(prefix="cold1171-") as tmp:
            dirty=a.link/(lead+"-1-stop")/"hidden.bin"
            cold=pair.recovery(a,arm,pending,int(lead),case,dirty,Path(tmp)/"retry")
            case["recovery"]={k:cold[k] for k in ("final_status","source_generations","retry_maps","map_coverage")}
        result["phases"][lead]=case
        print(lead,case["timing"],case["recovery"],flush=True)
    result["continuous_collector"]=collector.run(SimpleNamespace(pair=a.pair,stimulus=a.stimulus,
                                          out=a.out/"collector",bin=a.bin),ref)
    pins=[REF,SIDE,LUA,TB/"link1171.svh",Path(link.__file__),Path(__file__),Path(pair.__file__),
          Path(collector.__file__),Path(link.snes.__file__),live.BENCH,live.RTL,Path(live.__file__),
          a.link/"pack/planner.elf",*(a.board/(m+".sv") for m in live.MODULES)]
    result["files"]={p.name:sha(p) for p in pins}
    (a.out/"result.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","link","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin",
              "mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
