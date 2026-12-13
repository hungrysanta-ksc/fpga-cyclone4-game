# SPDX-License-Identifier: MIT
"""Audit paired map and tile streams, DMA completions, display writes and receipts."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median

from report_nes_split1204 import compare
from report_nes_lease1185 import BLANK, CLOCK, digest, rows
from replay_nes_residency1205 import supply, scene, load_pages
from test_nes_residency1205 import P, HISTORY, FILTER, BENCH, hw


def ms(ticks):
    return round(ticks*1000/CLOCK,4)


def tile_check(rtl,stride,lead,needed):
    selected = [r for r in rows(HISTORY) if r[0]==stride]
    paths = [rtl/f"tiles{lead}-{c}.txt" for c in (0,1)]
    (control,baseline),(tiles,times) = map(lambda path:supply(path,stride),paths)
    assert control == tiles
    assert list(tiles)==list(times)==list(baseline)==[r[1] for r in selected]
    banks = [{},{}]
    totals = Counter()
    spare = []
    for _,g,bank,cold,*_,ticks in selected:
        resident = banks[bank]
        actual = [(int(k==1),slot) for k,slot,_ in tiles[g]]
        demand = [k for k,v in sorted(needed[g].items()) if k==(0,0) or resident.get(k)!=v]
        assert actual==demand and bank==times[g][0]==baseline[g][0]
        for k,s,data in tiles[g]:
            key = (int(k==1),s)
            value = needed[g][key]
            assert value[0][0]==k and value[1]==data
            resident[key]=value
        assert all(resident[key]==v for key,v in needed[g].items())
        if cold:
            continue
        _,duration,grants,chr_count,cpu,wait = times[g]
        assert baseline[g][2]==baseline[g][3]==chr_count and not baseline[g][4]
        assert grants>=chr_count and cpu>0
        totals.update(tile_bytes=sum(len(t[2]) for t in tiles[g]),chr_grants=chr_count,
                      cpu_grants=grants-chr_count,stall_clocks=wait,
                      control_stall_clocks=baseline[g][5],extra_ready_clocks=duration-baseline[g][1])
        spare.append(((ticks*CLOCK+83999999)//84000000-duration,g))
    return dict(totals,peak_ready_clocks=max(r[1] for g,r in times.items() if g>906),
                minimum_map_minus_tile_clocks=min(spare)[0],tight_generation=min(spare)[1],
                max_extra_clocks=max(r[1]-baseline[g][1] for g,r in times.items() if g>906),
                pair_sha256=[digest(p) for p in paths])


def screen(folder,stride,delay,prefixes=False):
    inputs=json.loads((folder/"inputs.json").read_text())
    events=rows(folder/"events")
    assert [e[0] for e in events]==[r[1] for r in rows(HISTORY) if r[0]==stride and not r[3]]
    dma=defaultdict(list)
    for row in (folder/"dma-events").read_text().splitlines():
        g,kind,*data=row.split()
        dma[int(g)].append((kind,*map(int,data)))
    assert list(dma)==[e[0] for e in events]
    sides={r[0]:r[1:] for r in rows(folder/"sides.txt")}
    totals=Counter()
    checked=[]
    for g,bank,start,done,first,last,show,ack,line,chunks in events:
        scan,b,ready,_,_,_,_,count,runs=inputs[str(g)]
        assert bank==b
        assert (1<=chunks<=count+1 if prefixes else chunks==(count+127)//128)
        wait=0 if g==907 else round(delay*CLOCK/1000)
        assert start+wait+scan<=done<first<=last<show<ack and 225<=line<=246
        assert dma[g][-1]==("show",show,line)
        begins=[v[1:] for v in dma[g] if v[0]=="begin"]
        ends=[v[1:] for v in dma[g] if v[0]=="end"]
        assert len(begins)==len(ends)==runs+1
        assert begins[0][0]==first and begins[-1][0]==last
        assert begins[0][2:]==(0,4,22,4*count)
        assert sides[g][0]==ready+wait and begins[1][0]>=start+wait+ready
        assert sum(r[-1] for r in begins[1:])==sum(sides[g][1:])
        for j,((t,sl,ch,mode,port,size),(end,el,channel)) in enumerate(zip(begins,ends)):
            assert ch==channel and 225<=sl<=el<=261 and t<end<show
            assert j==0 or ends[j-1][0]<t
            if port==4:
                assert show-t<22*1364
        checked.append((done-start-wait-scan,g))
        totals.update(map_bus=4*count,tile_bus=sides[g][1],palette=sides[g][2],oam=sides[g][3])
    gaps=[round((b[6]-a[6])/BLANK) for a,b in zip(events,events[1:])]
    assert min(gaps)>=1
    return dict(totals,frames=len(events),intervals=sum(gaps),gap_histogram=dict(Counter(gaps)),
                first_display_from_start_ms=ms(events[0][6]-events[0][2]),
                latest_display_line=max(e[8] for e in events),final_ack=events[-1][7],
                slowest_map_check_ms=ms(max(checked)[0]),slowest_map_generation=max(checked)[1],
                median_map_check_ms=ms(median(t for t,g in checked)),
                missed_after=[a[0] for i,a in enumerate(events[:-1]) if gaps[i]>1],
                events_sha256=digest(folder/"events"),dma_sha256=digest(folder/"dma-events"))


def report(work):
    pages,oracle,hashes=load_pages(P)
    assert pages==oracle
    writes,needed,side=scene(P,oracle,hashes)
    result={}
    for stride in (1,2):
        ref=compare([r for r in rows(HISTORY) if r[0]==stride],pages,writes,needed,side)
        assert (ref["stale_tile_pages"],ref["stale_oam_pages"])==((0,0) if stride==1 else (19,11))
        for lead in (6,24):
            rtl=work/"rtl04"
            service=tile_check(rtl,stride,lead,needed)
            assert service["tile_bytes"]==ref["rebound_tile_bytes"]
            item={"shared_rom":service,"prior_plan":{key:ref[key] for key in
                  ("pages","skipped","original_tile_bytes","stale_tile_pages","stale_oam_pages")}}
            for mode in ("continuous01","fixed01","delay6","delay8","delay10"):
                path=work/mode/f"s{stride}-p{lead}-c1"
                delay=int(mode[5:]) if mode.startswith("delay") else 0
                measured=screen(path,stride,delay)
                assert measured["tile_bus"]==service["tile_bytes"]
                assert measured["frames"]==ref["pages"] and measured["map_bus"]==4*ref["map_bytes"]
                assert measured["oam"]==ref["oam_span_bytes"] and measured["palette"]==ref["palette_span_bytes"]
                if mode=="continuous01":
                    assert measured["intervals"]==ref["pages"]-1
                if not delay:
                    control=path.with_name(path.name[:-1]+"0")
                    reference=screen(control,stride,0)
                    measured["control_final_ack"]=reference["final_ack"]
                    measured["same_display_timeline"]=measured["events_sha256"]==reference["events_sha256"]
                    assert measured["same_display_timeline"] and measured["dma_sha256"]==reference["dma_sha256"]
                item[mode]=measured
            result[f"stride{stride}_lead{lead}"]=item
    return dict(stage=1205,frequency=CLOCK,rtl_sha256=digest(FILTER),bench_sha256=digest(BENCH),
                map_trace_sha256=digest(rtl/"map.txt"),
                board_inputs={m:digest(P/"nes-board1194/fit08/inputs"/(m+".sv")) for m in hw.MODULES[:4]},
                scope="Offline replay of compiled demand and map pages. Shared-ROM/CPU request stress in RTL; native 65816 and DMA with timed cart callbacks. No capture, ARM planner, HDMA playback, board placement or physical FPS claim.",
                data=result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    args.out.write_text(json.dumps(report(args.work),indent=2)+"\n",encoding="utf8")
