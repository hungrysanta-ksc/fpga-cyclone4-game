# SPDX-License-Identifier: MIT
"""Compare the original capture lease, host COMMIT and final display independently."""
import argparse
import json
import re
from pathlib import Path
from report_nes_lease1185 import CLOCK, digest, measures, rows
from test_nes_row1187 import ROOT


def trace(path):
    fields = ("last_map_d2","metadata_read","raw_read","end_enqueued",
              "prepared_d3","commit_enqueued","source_release")
    return {gen:dict(zip(fields, values, strict=True))
            for gen,*values in rows(path/"input-timing")}


def span(values):
    v=list(values)
    return [min(v), max(v)]


def report(work):
    prior=json.loads((ROOT/"analysis/nes-row1189.json").read_text())
    series=work/"series02"
    control=work/"control02"
    probe=work/"candidate02"
    old=trace(control)
    new=trace(probe)
    all_frames=trace(series)
    assert set(old)==set(new)=={r["generation"] for r in prior["targets"]}
    assert list(all_frames)==list(range(905,976))
    assert (control/"d1.hex").read_bytes()==(probe/"d1.hex").read_bytes()
    for d in (probe,control):
        assert "PASS1189 native input profile" in (d/"input.log").read_text()
    assert "PASS1187 71" in (series/"phase0.log").read_text()
    for target in old:
        a,b=old[target],new[target]
        assert a["last_map_d2"]<a["metadata_read"]<a["raw_read"]<a["end_enqueued"]<a["prepared_d3"]<a["commit_enqueued"]<a["source_release"]
        assert b["metadata_read"]<b["raw_read"]<b["end_enqueued"]<b["source_release"]<b["last_map_d2"]<b["prepared_d3"]<b["commit_enqueued"]
    warm={g:r for g,r in all_frames.items() if g>=907}
    ret=rows(series/"returns0.txt")
    previous_returns=rows(ROOT.parent/"probes/nes-row1189/sim07/returns0.txt")
    assert all(a[0]==b[0] and a[2:7]==b[2:7] and a[1]==all_frames[a[0]]["source_release"]
               for a,b in zip(ret,previous_returns,strict=True))
    wire_gains=[b[1]+b[7]-a[1]-a[7] for a,b in zip(ret[2:],previous_returns[2:])]
    res=dict(deadline=35102,frames=len(warm),release_range=span(r["source_release"] for r in warm.values()),
             on_time=sum(r["source_release"]<=35102 for r in warm.values()),
             target_count=len(old),on_time_targets=sum(r["source_release"]<=35102 for r in new.values()),
             baseline_last_map_to_metadata=span(r["metadata_read"]-r["last_map_d2"] for r in old.values()),
             baseline_metadata_to_raw=span(r["raw_read"]-r["metadata_read"] for r in old.values()),
             baseline_raw_to_commit=span(r["commit_enqueued"]-r["raw_read"] for r in old.values()),
             candidate_raw_to_release=span(r["source_release"]-r["raw_read"] for r in new.values()),
             complete_input_gain_clocks=span(wire_gains),target_d1_digest=digest(probe/"d1.hex"),
             old_targets=old,new_targets=new,trace_sha=digest(series/"input-timing"),
             phase_fixture=(series/"phase1-reuse.txt").read_text().strip(),phases={})
    assert (series/"returns0.txt").read_bytes()==(series/"returns1.txt").read_bytes()
    assert (series/"journal0.txt").read_bytes()==(series/"journal1.txt").read_bytes()
    for i in (1,2):
        name=f"phase{i}"
        p=res["phases"][name]={}
        for mode in ("ok","stopside"):
            path=work/f"input-{mode}"/name/"events"
            ev=rows(path)
            assert all(r[1]<=r[1]+r[6]<=r[1]+r[5]<r[2]<r[9]<r[3] and 225<=r[4]<=246 for r in ev)
            full=[r[0] for r in ev if r[8]]
            assert full==([] if mode=="ok" else [916,917])
            p[mode]=dict(**measures(ev),max_line=max(r[4] for r in ev),full=full,sha=digest(path))
        base=prior["phases"][name]["input"]
        p.update(vblanks_1189=base["vblanks"],ack_1189=base["until_ack"],
                 ack_gain_ms=(base["until_ack"]-p["ok"]["until_ack"])*1000/CLOCK)
        ref=rows(ROOT.parent/f"probes/nes-row1189/cpu07-input/{name}/events")
        cur=rows(work/f"input-ok/{name}/events")
        p["changed_intervals"]={cur[j][0]:[x,y] for j in range(1,len(cur))
            if (x:=round((ref[j][2]-ref[j-1][2])/357368)) !=
               (y:=round((cur[j][2]-cur[j-1][2])/357368))}
    res["guards"]={}
    for guard,msg in {"next_capture":"PASS1190 successor","cancel_queue":"PASS1190 early",
                      **{f"guard{i}":"PASS1187 guard" for i in range(1,5)}}.items():
        p=series/f"{guard}.log"
        assert msg in p.read_text()
        res["guards"][guard]=digest(p)
    unit=work/"unit02/unit.log"
    assert "PASS1190 full queue" in unit.read_text()
    res["guards"]["queue_wrap_full_stop"]=digest(unit)
    assert "PASS1190 superseded" in (work/"unit02/snapshot.log").read_text()
    res["guards"]["superseded_snapshot"]=digest(work/"unit02/snapshot.log")
    fit=work/"fit04/output_files"
    s=(fit/"board.fit.summary").read_text()
    def count(label):
        m=re.search(re.escape(label)+r" : ([\d,]+) / ([\d,]+)",s)
        return [int(v.replace(",","")) for v in m.groups()]
    m=re.search(r"; M9Ks\s*; (\d+) / (\d+)",(fit/"board.fit.rpt").read_text(errors="replace"))
    assert "Fitter Status : Failed" in s
    assert not re.search(r'Error \(332\d+\)',(work/"fit04/compile.log").read_text(errors="replace"))
    for f in ("nes_live_joint.sv","nes_native_spi165.sv","nes_native_queue1190.sv","nes_native_export203.sv"):
        assert digest(work/"fit02/inputs"/f)==digest(work/"fit04/inputs"/f)
    res["fit"]=dict(le=count("Total logic elements"),comb=count("Total combinational functions"),
                    m9k=list(map(int,m.groups())),routed_sta=None,sha=digest(fit/"board.fit.rpt"))
    res["scope"]="Archived 1189 capture, ARM event and ROM contention workloads, real input encoder/CDC/SPI and 65816 replay. Serial capture-seal-to-completed-input charged; early physical release never substitutes for D3 or final display ACK. No measured hardware FPS."
    return res


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args()
    a.out.write_bytes((json.dumps(report(a.work),indent=2)+"\n").encode())
