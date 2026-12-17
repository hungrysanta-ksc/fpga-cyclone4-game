# SPDX-License-Identifier: MIT
"""Keep phase replay, transfer equivalence, and the full device ledger separate."""
from pathlib import Path
import json
import re
import sys
import tempfile
from build_nes_slot1219 import integrate
from report_nes_sram1211 import (ROOT,P,BLANK,load,rows,audit,digest,placement,
                                block_cost,collect)


W=P/"nes-window1219"
BASE=P/"nes-window1218"
RTL=P/"nes-window1215/rtl01"


def cost(where):
    raw=(where/"output_files/board.map.rpt").read_text(errors="replace")
    levels={}
    for line in raw.splitlines():
        row=[v.strip() for v in line.split(";")]
        if len(row)>10 and row[1] in ("|nes_side1210:combined.side|","|nes_plan_batch206:transport|",
                 "|nes_direct206:direct_path|","|nes_stream1206:slots|","|nes_port1207:cart|") and "(" in row[2]:
            levels[row[1].strip("|")]=int(row[2].split()[0])
    assert len(levels)==5
    return levels


def area():
    final=W/"fit05"
    b=final/"inputs"
    early=W/"fit03/inputs"
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"staged"
        integrate(d)
        files={src.name:digest(src) for src in d.iterdir() if src.is_file()}
        assert all(digest(b/name)==sha for name,sha in files.items())
    changed=[name for name in files if digest(early/name)!=files[name]]
    assert sorted(changed)==sorted("nes_capture_lease201.sv nes_native_capture201.sv nes_direct206.sv nes_live_joint.sv nes_plan_batch206.sv".split())
    a=placement(final)
    old=placement(BASE/"fit01")
    logs=(final/"compile.log").read_text(errors="replace")
    assert "Reading SDC File" in logs and "Read_sdc failed" not in logs and "Found combinational loop" not in logs
    assert a["m9k"]==sum(block_cost(final).values())==56
    assert "Error (170011)" in logs and not a["fit"] and not a["sta_report"]
    delta={k:a[k]-old[k] for k in ("comb","logic_elements","registers","memory_bits","m9k")}
    assert delta["comb"]<0
    return dict(board=a,over_comb=a["comb"]-15408,change_vs_1218=delta,
                precommit_disabled=placement(W/"fit03")["comb"],
                inclusive_comb_1218=cost(BASE/"fit01"),inclusive_comb_final=cost(final),
                source_sha256={k:files[k] for k in sorted(files) if digest(BASE/"fit01/inputs"/k)!=files[k]})


def wire_limit(log,cap,lead,events):
    # Optimistic lower bound: all changed slots known immediately, no
    # zero tile, END, E8, turnaround, CPU or tile latency. Allow splitting
    # the wire across idle gaps. $2118 denotes the first tile DMA deadline.
    starts={int(g):int(t) for g,t in re.findall(r"BEGIN1214 (\d+) (\d+)",log)}
    occupied=sorted((int(a),int(b)) for a,b in re.findall(
        r"(?:ARM1214 \d+ \d+ \d+|SERVICE1217 \d+ \d+) (\d+) (\d+)",log))
    assert all(b<=c for (a,b),(c,d) in zip(occupied,occupied[1:]))
    transfers={}
    for line in (RTL/f"tiles{lead}-1.txt").read_text().splitlines():
        fields=line.split()
        if fields[0]=="T" and fields[3]!="2":
            g=int(fields[2])
            transfers[g]=transfers.get(g,0)+1
    first={}
    for line in (BASE/f"cpu04/s1-p{lead}-c1/dma-events").read_text().splitlines():
        f=line.split()
        if f[1]=="begin" and f[6]=="24":
            first.setdefault(int(f[0]),int(f[2]))
    misses=[]
    for g,bank,seal,*_ in events:
        n=transfers.get(g,0)
        if n==0:
            continue
        raw,end,release,done,ready=cap[g]["E"][0]
        a=starts[g]+done
        b=starts[g]+end+first[g]-seal
        wire=4*n+8*((n+15)//16)
        # Pin replay uses 2 x 41.236 ns per bit at 10 ns per simulated tick.
        cost=(wire*659776+9999)//10000
        free=max(0,b-a)-sum(max(0,min(b,u)-max(a,t)) for t,u in occupied)
        if cost>free:
            misses.append([g,n,wire,cost,free,cost-free])
    return dict(columns=["g","changed","min_wire_bytes","min_clocks","idle","short"],
                all_changed_before_first_tile_dma_misses=misses)


def report(refs,guard):
    cap=W/"cap01"
    capture=load(cap/"collected.txt")
    log=(cap/"capture.log").read_text()
    prior=(BASE/"cap01/capture.log").read_text()
    for pattern in (r"(?:BEGIN|ARM)1214 [0-9 ]+",r"(?:SERVICE1217|RETIRE1218) [0-9 ]+"):
        a=re.findall(pattern,log)
        assert a and a==re.findall(pattern,prior)
    assert digest(cap/"collected.txt")==digest(BASE/"cap01/collected.txt")
    assert digest(W/"timed01/stream.txt")==digest(BASE/"timed01/stream.txt")
    assert "PASS1207 capture" in log and "PASS1211 SRAM" in log
    for marker in ("PASS1211 corrupt history","PASS1207 guards","PASS1211 rows"):
        assert marker in (cap/"guards.log").read_text()
    obs=json.loads((W/"timed01/observed.json").read_text())
    assert obs["peak_release"]<=35102
    frames,needed=collect(W/"timed01")
    observed=[(int(g),int(j),int(v,16)) for g,j,v in re.findall(r"WORD1219 (\d+) (\d+) ([0-9a-fA-F]+)",log)]
    expected=[]
    issues=[]
    pixels=legacy=0
    for g,(commands,*_) in frames.items():
        for j,(at,k,s,t,m) in enumerate(commands):
            issues.append((g,j,at))
            if j:
                expected.append((g,j-1,(k<<29)|(s<<21)|(t<<8)|m))
                pixels+=len(needed[g][k,s][1])
                legacy+=7+k
    assert expected==observed
    for i in range(2):
        for top,marker in (("slot1219_tb",f"PASS1219 precommit refs {len(expected)} pixels {pixels}"),
                           ("plan569_tb","PASS569 STOP=16 faults=3 reuse=1 retire=1")):
            data=(refs/f"{top}{i}.log").read_text()
            assert marker in data and "** Fatal:" not in data
    assert "PASS1211 stall 401 records 4812 bytes" in (guard/"stall.log").read_text()
    assert "PASS1215 late 20 cold 42" in (guard/"late.log").read_text()
    prev=json.loads((ROOT/"analysis/nes-window1218.json").read_text())
    first=json.loads((ROOT/"analysis/nes-window1210.json").read_text())
    phases={}
    for lead in (6,24):
        assert issues==[tuple(r[:3]) for r in rows(RTL/f"timing{lead}.txt")]
        key=str(lead)
        before=prev["phases"][key]
        stats=audit(BASE/"cpu04",lead,capture,RTL,first["phases"][key])
        stats=json.loads(json.dumps(stats))
        for k,v in stats.items():
            assert v==before[k],k
        events=rows(BASE/f"cpu04/s1-p{lead}-c1/events")
        assert len(events)==69 and all(b[6]>a[6] and b[2]-a[2]==BLANK for a,b in zip(events,events[1:]))
        assert all(e[6]<e[7] and 225<=e[8]<=246 for e in events)
        assert stats["intervals"]==68 and stats["gap_histogram"]=={"1":68}
        phases[key]=dict(stats,optimistic_e9=wire_limit(log,capture,lead,events),ack_delta_1218=0,ack_delta_1217=before["ack_delta_1217"],
                         commit_D2_after_display_ack=before["commit_D2_after_display_ack"])
    return dict(scope="71 live collector frames and indexed RAM reads. E9 decode + tile205 checked separately with a synchronous ROM. Re-audit the 1218 primed CPU and earlier ROM timing only with identical issues, data and SPI service. No indexed ARM E9 in those slots, no physical FPS.",
        area=area(),traffic={k:v for k,v in obs.items() if k not in ("columns","timing")},
        refs=dict(count=len(expected),checked_tile_bytes=pixels,legacy_payload_if_all=legacy,
                  indexed_payload_if_all=4*len(expected),includes_cold=True,includes_headers_or_fences=False),
        checks=["223 patch positions, flip, top/bottom clipping, cartridge priority",
                "invalid index, high bit, stale generation, STOP pending, short payload",
                "sealed pre-COMMIT reference + END, legacy refused, epoch invalidation, handoff",
                "legacy 512B alternate rows, STOP at 16 boundaries, three malformed cases",
                "20 late cancellations, 42 complete bank reseeds, history corruption and queue wrap"],
        phases=phases)


if __name__=="__main__":
    result=report(Path(sys.argv[1]),Path(sys.argv[2]))
    Path(sys.argv[3]).write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["area"]["change_vs_1218"],result["traffic"]["peak_release"],result["refs"])
    for lead,d in result["phases"].items():
        print(lead,d["intervals"],d["latest_display_line"],d["final_ack"],d["ack_delta_1217"])
