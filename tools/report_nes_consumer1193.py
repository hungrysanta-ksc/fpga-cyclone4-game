# SPDX-License-Identifier: MIT
"""Compare fixed and independently admitted source epochs using observed DMA bus cycles."""
import argparse
import json
from pathlib import Path

from report_nes_dma1191 import read_dma
from report_nes_lease1185 import BLANK, CLOCK, digest, rows
from report_nes_overlap1192 import summarize

CASES = ("fixed-old01", "fixed-dma01", "ready-control-fixed", "ready-fixed02",
         "ready-common1192", "ready-controlA", "ready-dmaA", "free-control",
         "free-dma", "ready-stop01", "service-fixed", "service-fast", "ppu-fixed")


def collect(folder):
    report = summarize(folder)
    frames, summary = report["frames"], report["summary"]
    events = rows(folder / "events")
    dma, _ = read_dma(folder / "dma-events")
    calendar = rows(folder / "input-calendar")
    arms = [json.loads(s) for s in (folder / "arm-timeline.jsonl").read_text().splitlines()]
    polls = {r[0]:r[1:] for r in rows(folder / "ready-events")} if (folder / "ready-events").is_file() else {}
    assert [a["request"]["gen"] for a in arms] == list(range(907, 977))
    assert all(a["request"]["borrow"] for a in arms[1:69] if a["request"]["gen"] not in (917,918))
    final_packets={g:t for g,op,size,t in rows(folder/"packets") if op==7}
    source_origin = events[0][1]
    sample = {}
    for i,(e,c) in enumerate(zip(events, calendar)):
        gen,first,shown,ack,line = e[:5]
        frame = frames[gen]
        assert c[1] == first and c[2] == frame["capture"]
        if polls:
            event,checked,first_poll,ready,count = polls[gen]
            assert event == first and checked == frame["row_checked"]
            assert first<first_poll<=ready and checked<=ready<=first+e[5]
            assert (count==1) == (first_poll>=checked)
        # The absolute dot of the reference line is unknown. Bound the end
        # of the prior VBlank's line 246 within a full line plus short-line jitter.
        low = shown-BLANK+(246-line)*1364-4
        high = low+1364+8
        if gen == 975:
            last = dma[975]
            assert [(d["kind"],d["bytes"]) for d in last]==[("map",64),("tile",16),("OAM",62)]
            sample=dict(source_capture=frame["capture"],prior_publish=events[i-1][2],
                prior_final_65816_ACK=events[i-1][3],prior_EA=frame["old_EA"],
                COMMIT_D2=frame["COMMIT_D2"],row_checked=frame["row_checked"],
                first_6068=first,ready_6069=polls.get(gen),DMAs=last,
                publish=shown,publish_line=line,final_ACK=ack,ARM_E0=frame["valid_ARM_E0"],
                preceding_246_end_bracket=[low,high],
                prior_EA_minus_capture=frame["old_EA"]-frame["capture"],
                capture_to_prior_246_upper=high-frame["capture"],
                D1_total_transactions=sum(t[0]=="D1" for t in arms[i]["wire"]),
                D1_total_bytes=sum(t[4] for t in arms[i]["wire"] if t[0]=="D1"),
                D1_sum_wire_master_clocks=sum(t[2]-t[1] for t in arms[i]["wire"] if t[0]=="D1"),
                D1_D2_complete_by_prior_246_upper={op:sum(t[0]==op and t[2]<=high for t in arms[i]["wire"]) for op in ("D1","D2")},
                D1_D2_complete_by_prior_246_lower={op:sum(t[0]==op and t[2]<=low for t in arms[i]["wire"]) for op in ("D1","D2")},
                COMMIT_lateness_lower_bound=frame["COMMIT_D2"]-high,
                row_check_lateness_lower_bound=frame["row_checked"]-high,
                pub_interval=round((shown-events[i-1][2])/BLANK))
    if (folder/"oam-port").is_file():
        actual=rows(folder/"oam-port")
        assert len(actual)==69 and actual[-1][0:2]==[975,62]
        for row,e in zip(actual,events):
            gen,n,at,begin,last,end_line=row
            if n:
                assert gen==e[0] and at<=last<e[2] and 225<=begin<=end_line<=246
        sample["OAM_B_bus_first_last"] = actual[-1][2:]
    ready=summary["cold_frames"]
    assert ready==([916,917] if "stop" in folder.parent.name else [])
    if ready:
        for g in ready:
            assert sum(d["bytes"] for d in dma[g] if d["kind"]=="map" and d["bytes"]==256) == 4096
            assert sum(d["bytes"] for d in dma[g] if d["kind"]=="verify VRAM" and d["bytes"]==256) == 4096
    return dict(vblanks=summary["vblanks"],first_master=source_origin,pub_gap=summary["gap_clocks"],
                last_65816_ACK=summary["until_ack"],last_ARM_E0=summary["until_ARM_E0"],
                last_effective_ACK=summary["until_effective_ACK"],g975=sample,
                public_lines=[min(e[4] for e in events),max(e[4] for e in events)],
                checked_at_first_query=sum(r[1]<=r[2] for r in polls.values()) if polls else None,
                last_ACK_to_next_query_clocks=[min(v),max(v)] if (v:=[events[i][1]-events[i-1][3] for i in range(1,len(events))]) else None,
                last_601c_to_next_6068=[min(v),max(v)] if (v:=[events[i][1]-final_packets[events[i-1][0]] for i in range(1,len(events))]) else None,
                captures=[r[2]-source_origin for r in calendar],
                publications=[r[2]-source_origin for r in events],
                cold_full=ready,source_return_master=[min(c[4]-c[2] for c in calendar),max(c[4]-c[2] for c in calendar)],
                hashes={p:digest(folder/p) for p in ("dma-events","events","arm-timeline.jsonl","input-calendar","sides.txt","board_bus.txt")}
                | ({"ready-events":digest(folder/"ready-events")} if polls else {}))


def comparison(a,b):
    return dict(identical_source_epochs=sum(t==u for t,u in zip(a["captures"],b["captures"])),
                earlier_public_vblank=sum(x-y>BLANK//2 for x,y in zip(a["publications"],b["publications"])),
                later_public_vblank=sum(y-x>BLANK//2 for x,y in zip(a["publications"],b["publications"])),
                VBlank_gain=a["vblanks"]-b["vblanks"],
                last_65816_ACK_gain=a["last_65816_ACK"]-b["last_65816_ACK"],
                last_ARM_E0_gain=a["last_ARM_E0"]-b["last_ARM_E0"],
                last_OAM_end_gain=(a["g975"]["DMAs"][-1]["last_bus"]-a["first_master"])-
                                  (b["g975"]["DMAs"][-1]["last_bus"]-b["first_master"]))


def run(work, baseline, board_series=None):
    out={"master_hz":CLOCK, "measured_release_reentry_clocks":[1040,1080],
         "service_floor":"In service/board cases a test-only $6067 blocks until at least 1080 master clocks after the previous final op7 $601C. The additional polling granularity is observed in last_601c_to_next_6068. This bounds sensitivity to coarser reentry, not a replay of the shipped queue ABI.",
         "cases":{}, "compare":{}, "source":"Recorded 907..975, 69 frames/68 display intervals",
         "scope":"Final linked ARM receiver and scheduled SPI; native replay SNES ROM and Mesen PPU callbacks. The source opportunities, cart replies and injection of the WRAM DMA program are fixtures. No physical FPS or release-image execution is implied by the 69-frame timings."}
    for phase in ("phase1","phase2"):
        cases = {k:collect(work/k/phase) for k in CASES}
        cases["1192-ready-on"] = collect(baseline/"ready-on01"/phase)
        cases["1192-fixed-on"] = collect(baseline/"fixed-on02"/phase)
        compared = {}
        for old,new,matched in (
            ("1192-fixed-on","fixed-old01",True),
            ("fixed-old01","fixed-dma01",True),
            ("fixed-dma01","ppu-fixed",True),
            ("fixed-old01","ready-control-fixed",True),
            ("ready-control-fixed","ready-fixed02",True),
            ("fixed-old01","ready-fixed02",True),
            ("1192-ready-on","ready-common1192",True),
            ("ready-controlA","ready-dmaA",True),
            ("free-control","free-dma",False),
            ("fixed-old01","free-dma",False),
            ("fixed-old01","service-fixed",True),
            ("ready-fixed02","service-fixed",True),
            ("free-dma","service-fast",False)):
            c=comparison(cases[old],cases[new])
            if matched: assert c["identical_source_epochs"]==69,(old,new,phase,c)
            compared[f"{old} -> {new}"]=c
        out["compare"][phase]=compared
        out["cases"][phase]=cases
        if board_series is not None:
            board_free=collect(work/"board-free"/phase)
            compared["1192 -> 1193 board, natural admission"]=comparison(cases["service-fast"],board_free)
            board_ref=collect(work/"board-refmatched"/phase)
            board_match=collect(work/"board-match"/phase)
            matched_board=comparison(board_ref,board_match)
            assert matched_board["identical_source_epochs"]==69
            compared["1192 -> 1193 board, same consumer and paired sources"]=matched_board
            board_control=collect(work/"board-control"/phase)
            board_tail=collect(work/"board-dma"/phase)
            board_fixed=collect(work/"board-fixed"/phase)
            board_stop=collect(work/"board-stop"/phase)
            # Test both consumers at identical, legally admitted source epochs.
            paired=comparison(board_control,board_tail)
            assert paired["identical_source_epochs"]==69
            compared["board-control -> board-dma"]=paired
            compared["fixed-old01 -> board-fixed"]=comparison(cases["fixed-old01"],board_fixed)
            assert compared["fixed-old01 -> board-fixed"]["identical_source_epochs"]==69
            compared["1192 ready (natural) -> 1193 ready (paired)"]=comparison(cases["service-fast"],board_tail)
            assert board_tail["last_601c_to_next_6068"][0]>=1080
            for which in ("service-fixed", "service-fast"):
                assert cases[which]["last_601c_to_next_6068"][0]>=1080
            compared["fixed 1192 -> 1193 board, same consumer"]=comparison(cases["service-fixed"],board_fixed)
            assert compared["fixed 1192 -> 1193 board, same consumer"]["identical_source_epochs"]==69
            cases.update({"board-free":board_free,"board-refmatched":board_ref,"board-match":board_match,"board-control":board_control,"board-dma":board_tail,"board-fixed":board_fixed,"board-stop":board_stop})
        for d in cases.values():
            del d["captures"],d["publications"]
    if board_series is not None:
        source=baseline/"series01"
        assert digest(board_series/"d1.hex")==digest(source/"d1.hex")
        for idx in range(2):
            def body(path):
                lines=iter(path.read_text().splitlines())
                observed=[]
                for row in lines:
                    gen,cycles,checks,count=map(int,row.split())
                    assert checks>0 and cycles>0
                    observed.append((gen,[next(lines).split() for _ in range(count)]))
                return observed
            assert body(board_series/f"journal{idx}.txt")==body(source/f"journal{idx}.txt")
        old_scan=rows(source/"durations0")
        new_scan=rows(board_series/"durations0")
        delta=[b[1]-a[1] for a,b in zip(old_scan,new_scan)]
        assert len(delta)==69 and [a[0] for a in old_scan]==[a[0] for a in new_scan]
        out["row_check_delta_84MHz_clocks"]=[min(delta),max(delta)]
        raw_returns=[r[-1] for r in rows(board_series/"input-timing")]
        assert len(raw_returns)==71 and min(raw_returns)>0 and max(raw_returns)<=35102
        out["board_source_return_raw"]=[min(raw_returns),max(raw_returns)]
        out["board_series"]={f:digest(board_series/f) for f in
            ("returns0.txt","durations0","durations1","journal0.txt","journal1.txt","blocks0.txt","input-timing","d1.hex")}
    return out


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("work","baseline","out"):
        parser.add_argument(arg,type=Path)
    parser.add_argument("--board-series",type=Path)
    args=parser.parse_args()
    args.out.write_bytes((json.dumps(run(args.work,args.baseline,args.board_series),indent=2)+"\n").encode("utf8"))
