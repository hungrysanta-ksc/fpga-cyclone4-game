# SPDX-License-Identifier: MIT
"""Summarize the continuous map comparison and the full 956/957 controls separately."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from measure_nes_dma1162 import FRAME_CLOCKS, RELEASE_CLOCKS


def read(path):
    return json.loads(path.read_bytes())


def run(a):
    series=read(a.series/"series.json")
    case=read(a.link/"hybrid1181.json")
    reference=read(Path(__file__).resolve().parents[1]/"analysis/nes-span1180.json")
    retry=read(a.retry/"checks.json")["retry"]
    stops=read(a.stops/"stops.json")
    pages=read(a.scanner/"pages.json")
    normal=[r for r in series["shapes"] if r["route"]=="sparse"]
    report=dict(routes=Counter(r["route"] for r in series["shapes"]),
                sparse_lengths=Counter(n for r in normal for half in r["lengths"] for n in half),
                frames=[907,975],map_only={},linked={},sources={})
    for key,rows in series["rows"].items():
        control=series["rows"]["cut39_"+key.split("_")[1]]
        gap=rows[-1][2]-rows[0][2]
        assert [r[0] for r in rows]==list(range(907,976))
        assert max(r[4] for r in rows)<=246
        assert all(0<=r[7]<RELEASE_CLOCKS for r in rows)
        assert sum(r[6] for r in rows)==69-len(normal)+2*key.endswith("_faults")
        report["map_only"][key]=dict(
            publication_gap_sum=gap, gap_delta=gap-(control[-1][2]-control[0][2]),
            last_ack=rows[-1][3],ack_delta=rows[-1][3]-control[-1][3],
            vblanks=round(gap/FRAME_CLOCKS),latest_public_line=max(r[4] for r in rows),
            receipt_margin_min=RELEASE_CLOCKS-max(r[7] for r in rows),
            full_updates=sum(r[6] for r in rows))
    for key,c in case["cases"].items():
        old=reference["cases"][key]
        assert c["cpu"][-1]["period"]==1 and c["cpu"][-1]["line"]<=246
        assert len(set(stops[key]))==24 and retry[key]["final_status"]==1
        assert list(retry[key]["map_coverage"].values())==[4096,4096]
        report["linked"][key]=dict(gap=[old["gap"],c["gap"]],
              ack=[old["cpu"][-1]["ack"],c["cpu"][-1]["ack"]],
              lines=[x["line"] for x in c["cpu"]],margin=[x["margin"] for x in c["rtl"]],
              rom=[x["rom"] for x in c["rtl"]],reject=c["reject"],
              stop_boundaries=len(stops[key]),retry=retry[key])
    assert len(pages)==147 and len(normal)==39
    limits=read(a.limits/"series.json")
    report["long_run_limits"]={}
    for lead in (6,24):
        hybrid=limits["rows"][f"cut2_{lead}"]
        direct=limits["rows"][f"cut39_{lead}"]
        assert [r[6] for r in hybrid]==[int(i%7==6) for i in range(69)]
        assert all(x[4]<=246 and x[7]<RELEASE_CLOCKS for x in hybrid)
        report["long_run_limits"][str(lead)]=dict(
            words_per_half=[1,4,5,16,37,38,39],
            final_words_per_half=38,limited_to_full=sum(r[6] for r in hybrid),
            gap_delta=hybrid[-1][2]-hybrid[0][2]-(direct[-1][2]-direct[0][2]),
            ack_delta=hybrid[-1][3]-direct[-1][3],
            last_lines=[direct[-1][4],hybrid[-1][4]],
            evidence_hash=hashlib.sha256((a.limits/"series.json").read_bytes()).hexdigest())
    report["clock_hz"]=case["master_hz"]
    report["source_limit_clocks"]=RELEASE_CLOCKS
    report["scope"]="69 map-only captures from a warm two-bank seed; synchronous tail scan and two bounded RTL exporters charged serially, sampled backpressure, Mesen WRAM DMA, map comparison and publication. 956/957 additionally exercise capture-to-display and tile/core ROM contention. Physical FPS unmeasured."
    for f in [a.series/"series.json",a.scanner/"pages.json",a.stops/"stops.json",
              a.retry/"checks.json",a.link/"hybrid1181.json"]:
        report["sources"][f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
    a.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("series","scanner","stops","retry","link","limits","out"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
