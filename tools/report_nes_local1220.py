# SPDX-License-Identifier: MIT
"""Compare each $2118 burst before and after native grant-window gating."""
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from build_nes_local1220 import local
from report_nes_sram1211 import (ROOT,P,load,rows,audit,digest,placement,block_cost)
from test_nes_local1220 import demands

W=P/"nes-window1220"
RTL=P/"nes-window1215/rtl01"
FIRST=(242*341-7*341-257)*4
OLD=P/"nes-window1218/cpu04"


def result(n):
    return json.loads((ROOT/f"analysis/nes-window{n}.json").read_text())


def area():
    work=W/"fit04"
    b=work/"inputs"
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp)/"board"
        local(stage)
        changed={}
        for src in stage.rglob("*"):
            if not src.is_file():
                continue
            name=src.relative_to(stage)
            sha=digest(src)
            assert sha==digest(b/name),name
            old=P/"nes-window1219/fit05/inputs"/name
            if not old.exists() or digest(old)!=sha:
                changed[str(name)]=sha
    cost=placement(work)
    prev=placement(P/"nes-window1219/fit05")
    assert cost["m9k"]==sum(block_cost(work).values())<=56
    logs=(work/"compile.log").read_text(errors="replace")
    assert cost["fit"] and cost["sta_report"] and "Full Compilation was successful" in logs
    assert not any(x in logs for x in ["Read_sdc failed","Found combinational loop","Critical Warning"])
    slacks=defaultdict(list)
    for test,val in re.findall(r"Worst-case (.*?) slack is ([-.0-9]+)",logs):
        slacks[test].append(float(val))
    assert len(slacks)==5 and all(len(a)==3 and min(a)>=0 for a in slacks.values())
    fit=(work/"output_files/board.fit.rpt").read_text(errors="replace")
    labs=int(re.search(r"Total LABs:\s+partially or completely used\s*;\s*(\d+) / 963",fit)[1])
    sta=(work/"output_files/board.sta.rpt").read_text(errors="replace")
    io={k:[int(a),int(b)] for k,a,b in re.findall(
        r"Unconstrained (Clocks|Input Ports|Output Ports)\s*;\s*(\d+)\s*;\s*(\d+)",sta)}
    assert io["Clocks"]==[0,0] and len(io)==3
    return dict(board=cost,labs=labs,comb_free=15408-cost["comb"],
                comb_delta=cost["comb"]-prev["comb"],worst_ns={k:min(x) for k,x in slacks.items()},
                unconstrained_setup_hold=io,changed_inputs=changed)


def capture():
    path=W/"cap01"
    cap=load(path/"collected.txt")
    log=(path/"capture.log").read_text()
    assert digest(path/"collected.txt")==digest(P/"nes-window1219/cap01/collected.txt")
    assert digest(W/"timed01/stream.txt")==digest(P/"nes-window1219/timed01/stream.txt")
    for name,marker in [("capture","PASS1207 capture"),("capture","PASS1211 SRAM"),
                        ("capture","PASS1214 ARM"),("guards","PASS1211 corrupt history, STOP write and two reseeds"),
                        ("guards","PASS1207 guards"),("guards/stall","PASS1211 stall 401 records 4812 bytes"),
                        ("guards/late","PASS1215 late 20 cold 42")]:
        check=(path/(name+".log")).read_text()
        assert marker in check and "** Fatal:" not in check
    words=[(int(g),int(j),int(v,16),int(t)) for g,j,v,t in re.findall(
        r"WORD1220 (\d+) (\d+) ([0-9a-fA-F]+) (\d+)",log)]
    with tempfile.TemporaryDirectory() as tmp:
        assert words==demands(Path(tmp)/"requests")
    peak=max(v["E"][0][2]-v["E"][0][1] for v in cap.values())
    assert peak<=35102
    return cap,dict(nonzero_slot_requests=len(words),prior_first_uses=result(1219)["refs"]["count"],
                    including_cold=True,peak_release=peak,margin=35102-peak,
                    guards=["STOP write, corrupt history, two reseeds","stall 401","late 20 cold 42",
                            "pending CHR STOP, blank restart, wrong aperture address"],
                    collector_sha256=digest(path/"collected.txt"))


def bursts(cpu):
    dma=defaultdict(list)
    for line in (cpu/"dma-events").read_text().splitlines():
        a=line.split()
        if a[1]=="begin" and a[6]=="24":
            dma[int(a[0])].append((int(a[2]),int(a[7])))
        if a[1]=="end" and a[4]=="4":
            assert int(a[3])<=246
    return dma


def measure(cap,mode,lead,risk):
    key=str(lead)
    cpu=W/f"cpu0{1+mode}"
    name=f"s1-p{lead}-c1"
    prev=result(1219)["phases"][key]
    meta=audit(cpu,lead,cap,RTL,result(1210)["phases"][key])
    assert meta["intervals"]==68 and meta["latest_display_line"]<=246
    assert meta["min_ack_to_capture"]>0
    table=W/f"rom04/source{mode}-{lead}.txt"
    if mode<2:
        assert digest(table)==digest(W/"rom03"/table.name)
    src=rows(table)
    assert [r[0] for r in src]==list(range(905,976))
    log=table.with_suffix(".log").read_text()
    assert "PASS1220" in log and "** Fatal:" not in log
    ends=defaultdict(dict)
    for g,idx,n,t in re.findall(r"DONE1220 (\d+) (\d+) (\d+) (\d+)",log):
        g=int(g)
        if g==975 and int(idx)==1 and ends[g]:
            break  # subsequent negative tests reuse this generation
        assert int(idx)==len(ends[g])+1
        ends[g][int(n)]=int(t)
    def warnings(directory):
        return re.findall(rb"Uninitialized memory read: \$([0-9a-fA-F]+)",(directory/name/"mesen.log").read_bytes())
    assert warnings(cpu)==warnings(OLD)
    now=bursts(cpu/name)
    before=bursts(OLD/name)
    slack={}
    range_slack=[]
    under=[]
    focus=[]
    worst=[]
    sides=rows(cpu/name/"sides.txt")
    for row,old,side,info in zip(rows(cpu/name/"events"),rows(OLD/name/"events"),sides,src[2:],strict=True):
        g,k,size,first,last,ready,reads,traffic=info
        assert row[:3]==old[:3] and row[0]==g and row[6]<row[7]
        assert k==len(ends[g]) and ends[g][size]==last and last<ready
        if mode and reads:
            assert FIRST<=first<FIRST+18*341*4
        seal=cap[g]["E"][0][1]
        assert side[:3]==[g,ready-seal,size]
        offset=seal-row[2]
        deadline=before[g][0][0]+offset
        actual=now[g][0][0]+offset
        assert actual>=ready
        slack[g]=deadline-ready
        worst.append(actual-ready)
        count=0
        misses=0
        for (a,n),(b,m) in zip(before[g],now[g],strict=True):
            assert n==m and b+offset>=ready
            count+=n
            # Can even the last tile of this burst be ready at burst start?
            # This test ignores the additional global FROZEN fence.
            margin=a+offset-ends[g][count]
            range_slack.append(margin)
            misses+=int(margin<0)
        assert count==size
        if misses:
            under.append(g)
        if g in risk:
            focus.append([g,deadline,first,ready,actual,misses,old[8],row[8],row[7]-old[7]])
    assert len(slack)==69 and len(focus)==13
    assert {x[0] for x in focus}==risk
    assert meta["final_ack"]<=prev["final_ack"]
    meta.update(focus_bursts=sum(len(now[g]) for g in risk),
                focus_late_bursts=sum(x[5] for x in focus),
                unchanged_mesen_warnings=len(warnings(cpu)),ack_delta_1219=meta["final_ack"]-prev["final_ack"],
                ack_delta_1217=meta["final_ack"]-result(1217)["phases"][key]["final_ack"],
                min_original_ready_margin=min(slack.values()),
                min_replayed_ready_margin=min(worst),original_first_miss_count=sum(x<0 for x in slack.values()),
                original_first_miss_13=sum(slack[g]<0 for g in risk),
                original_range_late_frames=len(under),original_range_late=sum(x<0 for x in range_slack),
                tile_bursts=len(range_slack),focus=focus,all_71_bytes=sum(r[2] for r in src),
                all_71_chr_grants=sum(r[6] for r in src),supply_sha256=digest(table))
    return meta


def report():
    cap,info=capture()
    risk={x[0] for x in result(1219)["phases"]["6"]["optimistic_e9"]["all_changed_before_first_tile_dma_misses"]}
    modes={name:{lead:measure(cap,m,lead,risk) for lead in (6,24)}
           for m,name in enumerate(["synthetic","window","alternate"])}
    return dict(scope="Dedicated direct image, immutable CHR. Separate collector, PSRAM and continuous 65816 replay. No physical FPS.",
                capture=info,area=area(),first_possible_grant=FIRST,
                qualification="synthetic 8 of 13, window lines 242..259 one in 12 before competition, alternate one in 24. No live CPU/DMC qualification.",
                focus_columns=["g","old_first_dma","first_accepted_chr","frozen","new_first_dma",
                               "old_bursts_late_even_without_fence","old_line","new_line","ack_delta"],
                phases=modes)


if __name__=="__main__":
    data=report()
    for name,leads in data["phases"].items():
        for phase,a in leads.items():
            print(name,phase,*(a[x] for x in ("intervals","latest_display_line","final_ack",
                  "ack_delta_1217","min_original_ready_margin","min_replayed_ready_margin",
                  "original_first_miss_13","original_range_late","tile_bursts")))
    Path(sys.argv[1]).write_bytes((json.dumps(data,indent=2)+"\n").encode())
