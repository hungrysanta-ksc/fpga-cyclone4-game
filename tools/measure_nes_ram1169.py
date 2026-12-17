# SPDX-License-Identifier: MIT
"""Timed early reads from collector RAM, M4 regeneration and first-VBlank replay."""
import argparse
import json
import re
import struct
import tempfile
from pathlib import Path
from types import SimpleNamespace

import measure_nes_rows1167 as rows
import test_nes_geometry230 as geometry
from measure_nes_live1166 import ROOT, master, sha, measure
from measure_nes_dma1162 import FRAME_CLOCKS, MASTER_HZ
from probe_nes_irq267 import IRQ, ELFFile

BASE=ROOT.parent/"probes"
REF=ROOT/"analysis/nes-rows1168.json"
RTL=ROOT/"src/nes/rtl/nes_row_spi1169.sv"
TB=ROOT/"tests/nes-functional/ram1169.svh"


def image(path):
    # Debug sections contain per-build paths. Compare every loaded byte.
    with path.open("rb") as fp:
        return [(s["p_vaddr"],s.data()) for s in ELFFile(fp).iter_segments() if s["p_type"]=="PT_LOAD"]


def interrupts(path):
    irq=IRQ(path)
    counts=[irq.call("SysTick_Handler")["instructions"] for _ in range(20)]
    assert int.from_bytes(irq.u.mem_read(irq.sy["ticks"],4),"little")==20
    assert re.search(r"#define\s+SYSTICK_DESIRED_MS\s+10\b",
                     (path.parent/"autoconf.h").read_text(errors="replace"))
    timer=irq.call("TIM2_IRQHandler")["instructions"]
    return dict(elf=sha(path),tick_ins=sorted(set(counts)),timer_ins=timer,
                entry_exit=24,period_ms=10)


def schedule(work,previous,irq,delay):
    # Relative to the first committed row. Count two periodic interrupts at
    # the tail (worst placement across idle gaps) plus one timer-sized service
    # per transfer. Account for the 33 synchronous RAM writes before issuing.
    span=-work[0]["at"]
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    tick=master(irq["entry_exit"]+3*max(irq["tick_ins"]))
    commit=master(sum(previous.values())*3)
    cursor=delay+commit
    packets=[]
    for step in work:
        size=step["rx"]
        is_map=step["name"]=="row1167"
        ready=span+step["at"]+(34 if is_map else 0)
        cursor=max(cursor,ready)
        if size:
            end=cursor+master(size*256)
            packets.append(dict(ready=ready,start=cursor,end=end,size=size))
            cursor=end+service
        cursor+=master(step["ins"]*3)
    assert len(packets)==26 and sum(p["size"] for p in packets)==1896
    staged=cursor+master(296*256)+master(103*256)+2*service+2*tick-span
    prefix=max(0,staged)+master(4*256)+service
    assert span+prefix<MASTER_HZ*0.020
    peak=max(sum(p["size"] for p in packets if p["ready"]<=q["ready"]<=p["end"])
             for q in packets)
    return dict(ack_delay=delay,commit=commit,irq=2*tick+29*service,peak=peak,
                staged=staged,prefix=prefix,requests=packets)


def verify(cap,events,expected):
    text=(cap/"vsim.log").read_text(errors="replace")
    match=re.search(r"PASS RAM1169 packets=26 peak=(\d+) stop=1 stale=1 order=1",text)
    assert match and int(match[1])==expected["peak"]
    lines=(cap/"responses.txt").read_text().splitlines()
    assert len(lines)==26
    objects=[]
    i=0
    for r in events:
        def consume(sprite):
            nonlocal i
            index,start,data,end=lines[i].split()
            p=expected["requests"][i]
            assert (int(index),int(start),int(end))==(i,p["start"],p["end"])
            raw=bytes.fromhex(data)
            assert len(raw)==p["size"] and raw[:3]==bytes(3)
            assert raw[3]==(192 if sprite else 128+r["column"])
            i+=1
            return raw[3]&63,raw[4:]
        if r["cells"] and r["group"]<24:
            col,payload=consume(False)
            cells=list(struct.unpack("<33H",payload))
            assert cells==r["cells"]
            r.update(column=col,cells=cells)
        if r["y"] in (137,169):
            _,payload=consume(True)
            objects.extend(v for v, in struct.iter_unpack("<Q",payload))
            assert tuple(objects)==r["objects"]
            r["objects"]=tuple(objects)
    assert i==26 and len(objects)==26


def pilot(a):
    a.out.mkdir(parents=True,exist_ok=False)
    baseline=json.loads(REF.read_text())
    work=baseline["arm"]["work"]
    irq=interrupts(a.irq_elf)
    prior={}
    cfg=SimpleNamespace(capture=a.capture,wire=a.wire,inputs=a.inputs,
                        advance=True,baseline=a.baseline,out=a.out/"control")
    def cost(prev,events,seal):
        prior.update(prev)
    control=rows.arm_run(cfg,cost)
    assert control["work"]==work and min(prior.values())>0
    first=FRAME_CLOCKS+work[0]["at"]
    delays={str(r["lead"]):max(0,r["ack_clocks"]-first) for r in baseline["trials"]
            if r["policy"]=="compact"}
    assert set(delays)=={"24","6"}
    cases={}
    for key,delay in {**delays,"stress":round(MASTER_HZ*.001)}.items():
        case=schedule(work,prior,irq,delay)
        requests=a.out/(key+".txt")
        requests.write_text("".join(f"{p['start']} {p['size']}\n" for p in case["requests"]))
        with tempfile.TemporaryDirectory(prefix="ram1169-") as tmp:
            cap=Path(tmp)/"cap"
            geometry.main(["--stimulus",str(a.stimulus),"--out",str(cap),"--questa-bin",str(a.bin),
                           "--first","956","--last","957","--rows1167","--requests",str(requests)])
            for name in ("frame956.wire","frame957.wire","rows1167.txt"):
                assert sha(cap/name)==sha(a.capture/name),name
            def feed(prev,events,seal):
                assert prev==prior and seal==control["seal"]
                verify(cap,events,case)
            cfg.capture=cap
            cfg.out=a.out/key
            result=rows.arm_run(cfg,feed)
            assert image(cfg.out/"planner.elf")==image(a.out/"control/planner.elf")
            assert result==dict(control,elf=result["elf"])
            case["spi_sha256"]=sha(cap/"responses.txt")
            case["sources"]=json.loads((cap/"result.json").read_text())["source_pins"]
            for name in ("responses.txt","vsim.log"):
                (cfg.out/name).write_bytes((cap/name).read_bytes())
        cases[key]=case
        print(key,case["peak"],case["staged"],case["prefix"],flush=True)
    lo,hi=0,40000
    while hi-lo>1:
        mid=(hi+lo)//2
        if schedule(work,prior,irq,mid)["staged"]<=0:lo=mid
        else:hi=mid
    assert schedule(work,prior,irq,lo)["staged"]==0 and schedule(work,prior,irq,hi)["staged"]==1
    data=dict(cases=cases,previous=prior,irq=irq,frame=FRAME_CLOCKS,
              first_commit=first,latest_ack_for_staging=lo,cpi=3)
    (a.out/"timing.json").write_text(json.dumps(data,indent=2)+"\n")


def bus(a):
    timing=json.loads((a.arm/"timing.json").read_text())
    cases=timing["cases"]
    assert len({c["prefix"] for c in cases.values()})==1
    a.arm=a.arm/"24"
    result=measure(a,early={"ram":cases["24"]["prefix"]})
    assert len(result["trials"])==2
    for row in result["trials"]:
        assert row["period"]==1 and row["line"]<=246 and row["margin"]>=0
        assert row["cancel_map_bytes"]==[0,16] and row["rtl"]["tile_reads"]==144
        assert row["rtl"]["core_reads"]>0 and row["rtl"]["tile_during"]>0
        assert row["ack_clocks"]>row["display_clocks"]
        cold=result["cold_restore"][row["lead"]]
        assert cold["final_status"]==1 and sorted(cold["map_coverage"].values())==[4096,4096]
    result.update(scope=__doc__,timing=timing)
    result["limits"]=[
        "Single eligible 957 page. Sequential collector, ARM and 65816/shared port replays.",
        "Previous ACK supplied by repeating 1168 phase, plus 1ms stress. Not a measured 956 display.",
        "10ms SysTick, allocated exception overhead and one timer-sized IRQ per transfer. No hardware WCET.",
        "Sample enables model SPI edges. No asynchronous pin CDC, full RUN, FIT or physical FPS.",
        "Output SPI byte costs, modeled ROM contention and separate legacy full refresh after STOP."]
    for p in (Path(__file__),REF,RTL,TB,Path(rows.__file__),Path(geometry.__file__),
              ROOT/"tools/probe_nes_irq267.py",ROOT/"tests/nes-functional/geometry230_tb.sv",
              TB.with_name("rows1167.svh"),rows.SOURCE):
        result["provenance"][p.name]=sha(p)
    (a.out/"result.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for opt in ("out","capture","baseline","inputs","wire","arm","rom","board","bin","mesen",
                "legacy-client-trace","legacy-packets","irq-elf","stimulus"):
        parser.add_argument("--"+opt,type=Path,required=opt in ("out","bin"))
    args=parser.parse_args()
    (bus if args.arm else pilot)(args)
