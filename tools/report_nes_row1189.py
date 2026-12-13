# SPDX-License-Identifier: MIT
"""Measure the original collector lease separately from output visibility."""
import argparse
from math import ceil
from pathlib import Path
import json
import re

from report_nes_row1188 import digest, earliest, limits
from report_nes_lease1185 import CLOCK, measures, rows
from test_nes_row1187 import ROOT


def summarize(work):
    previous = json.loads((ROOT / "analysis/nes-row1188.json").read_text())
    baseline = json.loads((ROOT / "analysis/nes-row1187.json").read_text())
    sim = work / "sim07"
    frames = list(range(907, 976))
    targets = previous["phases"]["phase1"]["late_before_scan"]
    assert len(targets) == 12 and 963 in targets
    data = rows(sim / "returns0.txt")
    assert [r[0] for r in data] == list(range(905, 976))
    assert (sim / "returns0.txt").read_bytes() == (sim / "returns1.txt").read_bytes()
    data = {r[0]: r for r in data[2:]}
    # The bench raw-to-host ratio is 46.934/12. The 32 host ticks per SPI bit
    # correspond to 2.625 MHz at the nominal 84 MHz used by the output replay.
    def source(gen):
        _, release, queries, records, cells, payload, blocks, tail = data[gen]
        assert cells == 957 and tail > 0 and release > 0
        # The last D1 block follows release (COMMIT), so do not charge its
        # payload or its D2 towards the pre-release lower bound. Its record is 12B.
        lower = ceil((payload - 12) * 8 * CLOCK / 2625000)
        assert lower <= release
        return dict(generation=gen, release=release, post_release_to_output=tail,
                    queries=queries, records=records, stored_cells=cells,
                    d1_payload=payload, blocks=blocks,
                    pre_release_payload_wire_lower_bound=lower,
                    bytes_to_move_before_seal_at_least=max(0,payload-12-35102*2625000//(8*CLOCK)))
    # Isolate the remaining input cost even if every map block were already
    # returned when capture seals. Timestamp values come from the wire task.
    profile = rows(work/"profile01/blocks.txt")
    profile_leases = {r[0]:r for r in rows(work/"profile01/returns.txt")}
    assert set(profile_leases)==set(targets)
    assert "PASS1189 native input profile 12 captures" in (work/"profile01/input.log").read_text()
    event_dir=ROOT.parent/"probes/nes-row1188/arm01"
    traced=json.loads((event_dir/"events.json").read_text())
    reference=earliest(ROOT.parent/"probes/nes-cart1187/source03",traced,6)
    def target_source(g):
        r=source(g)
        r["previous_last_e1_from_output"]=reference[g][0]
        tx=[v for v in profile if v[0]==g]
        phy=profile_leases[g]
        assert len(tx)==r["blocks"] and sum(v[3] for v in tx)==r["d1_payload"]
        assert phy[2:7]==data[g][2:7]
        assert all(a<=b<=c<=d<=e for _,_,_,_,a,b,c,d,e,_ in tx)
        m=[v for v in tx if v[2]]
        assert m and [v[1] for v in m]==list(range(len(m)))
        assert tx[-1][3]==12 and tx[-1][-1]==1
        r["input_detail"]=dict(measured_release=phy[1],map_blocks=len(m),map_payload=sum(v[3] for v in m),
            map_end_d2=m[-1][8],tail_from_last_map_pop=phy[1]-m[-1][8],
            before_last_map_pop=dict(ready_wait=sum(v[5]-v[4] for v in m),
                  d0=sum(v[6]-v[5] for v in m),d1=sum(v[7]-v[6] for v in m),
                  d2=sum(v[8]-v[7] for v in m)))
        return r
    leases = [source(g) for g in frames]
    result = dict(deadline=35102,
                  raw_clock_period_sim_ns=46.934, host_clock_period_sim_ns=12,
                  nominal_host_hz=84000000, spi_divisor=32,
                  returns_sha256=digest(sim / "returns0.txt"),
                  source_lease_range=limits([r["release"] for r in leases]),
                  within=sum(r["release"] <= 35102 for r in leases),
                  targets=[target_source(g) for g in targets],
                  within_targets=sum(data[g][1] <= 35102 for g in targets),
                  within_from_first_output=sum(data[g][7] >= 0 for g in frames),
                  external_row_bytes_written=sum(r["stored_cells"] * 2 for r in leases),
                  external_row_bytes_read=sum(r["stored_cells"] * 2 for r in leases),
                  phases={})
    assert "PASS1187 71 generations and STOP full recovery" in (sim / "phase0.log").read_text()
    result["trace_sha256"]=dict(arm=digest(event_dir/"planner.elf"), events=digest(event_dir/"events.json"),
                                block_profile=digest(work/"profile01/blocks.txt"),
                                row_spool=digest(work/"fit03/inputs/nes_row_spool1189.sv"))
    assert "PASS1189 next capture" in (work/"profile01/spool.log").read_text()
    result["spool_guards_sha256"]=digest(work/"profile01/spool.log")
    for n in range(1,5):
        assert "PASS1187 guard" in (sim / f"guard{n}.log").read_text()
    result["guards"] = {f"guard{n}":digest(sim/f"guard{n}.log") for n in range(1,5)}
    result["board_fixture_sha256"] = (sim/"phase1-reuse.txt").read_text().strip()
    for i, lead in enumerate((6,24)):
        ph=f"phase{i+1}"
        old = previous["phases"][ph]["ok"]
        base = baseline["phase"][ph]["baseline1180"]
        p = result["phases"][ph] = dict(lead=lead,journal_sha256=digest(sim/f"journal{i}.txt"))
        scans=rows(sim/f"durations{i}")
        assert [r[0] for r in scans]==frames
        p["history_tag_reads"] = sum(r[2] for r in scans)
        p["output_verification_clocks"]=limits([ceil(r[1]*CLOCK/84000000) for r in scans])
        for name in ("ok", "stopside", "reference", "input"):
            path=work/f"cpu07-{name}"/ph
            ev=rows(path/"events")
            stats=measures(ev)
            assert all(r[1] < r[1]+r[5] < r[2] < r[9] < r[3] and 225<=r[4]<=246 for r in ev)
            full=[r[0] for r in ev if r[8]]
            assert full==([916,917] if name=="stopside" else [])
            stats.update(max_line=max(r[4] for r in ev), full=full, sha256=digest(path/"events"))
            if name == "ok":
                for ident, ref in (("1188",old),("1180",base)):
                    stats[f"gain_{ident}_vblanks"]=ref["vblanks"]-stats["vblanks"]
                    stats[f"gain_{ident}_ack_ms"]=(ref["until_ack"]-stats["until_ack"])*1000/CLOCK
            p[name]=stats
        p["equal_input_gain_vblanks"]=p["reference"]["vblanks"]-p["input"]["vblanks"]
        p["equal_input_gain_ack_ms"]=(p["reference"]["until_ack"]-p["input"]["until_ack"])*1000/CLOCK
    fit=work/"fit03/output_files"
    summary=(fit/"board.fit.summary").read_text()
    assert "Fitter Status : Failed" in summary
    def count(label):
        v=re.search(re.escape(label)+r" : ([\d,]+) / ([\d,]+)",summary)
        return [int(n.replace(",","")) for n in v.groups()]
    m=re.search(r"; M9Ks\s*; (\d+) / (\d+)",(fit/"board.fit.rpt").read_text(errors="replace"))
    result["fit"] = dict(le=count("Total logic elements"), comb=count("Total combinational functions"),
                         m9k=list(map(int,m.groups())), routed_sta=None, sha256=digest(fit/"board.fit.rpt"))
    result["scope"] = ("Canonical input rows, real compact collector, encoder, SPI and lease. Other source kinds use archived bytes. "
                       "Input host services each available D1 immediately. Output events use the 1188 ARM schedule at CPI 1 and archived ROM contention. "
                       "Independent 65816 replays include the legacy output origin and a matched serialized input prefix for both designs. "
                       "No physical FPS or routed timing result.")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    a.out.write_bytes((json.dumps(summarize(a.work),indent=2)+"\n").encode())
