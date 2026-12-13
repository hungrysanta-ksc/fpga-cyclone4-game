# SPDX-License-Identifier: MIT
"""Bind the same-input publication and ownership comparison to a complete Quartus build."""
import argparse
import json
import re
from pathlib import Path

from report_nes_lease1185 import CLOCK, digest, measures, rows
from test_nes_row1187 import ROOT


def quartus(build):
    output = build / "output_files"
    summary = (output / "board.fit.summary").read_text()
    report = (output / "board.fit.rpt").read_text(errors="replace")

    def utilization(text, pattern):
        match = re.search(pattern + r"\s*([0-9,]+) / ([0-9,]+)", text)
        if not match:
            raise ValueError(pattern)
        return [int(v.replace(",", "")) for v in match.groups()]

    status = re.search(r"Fitter Status : (.+?) - ", summary).group(1)
    sta = output / "board.sta.rpt"
    inputs = build / "inputs"
    return {
        "status": status,
        "device": re.search(r"^Device : (.+)$", summary, re.M).group(1),
        "le": utilization(summary, "Total logic elements :"),
        "comb": utilization(summary, "Total combinational functions :"),
        "m9k": utilization(report, r"; M9Ks\s+;"),
        "fit_report_sha256": digest(output / "board.fit.rpt"),
        "routed_sta_sha256": digest(sta) if status == "Successful" and sta.exists() else None,
        "source_sha256": {f.name: digest(f) for f in sorted(inputs.iterdir())
                          if f.name in {"board.qsf", "board.sdc", "nes_row_cart1187.sv",
                                        "fxpak_nes_screen137_top.sv", "nes_live_joint.sv",
                                        "nes_sink_bridge165.sv", "nes_native_spi165.sv",
                                        "list1186.hex", "sink-program.hex", "cdc181.sdc", "cdc576.sdc"} or "1191" in f.name},
    }


def checked_records(path):
    lines = iter(path.read_text().splitlines())
    frames = {}
    for header in lines:
        gen, _, _, count = map(int, header.split())
        frames[gen] = [tuple(int(word, 16) for word in next(lines).split())
                       for _ in range(count)]
    return frames


def verified_log(path, marker):
    content = path.read_text(errors="replace")
    if marker not in content or "# ** Fatal:" in content:
        raise ValueError(f"Missing successful guard in {path}")
    return digest(path)


def compare(fit, scan, normal, recovery, unit, stop, guards=None):
    guards = guards or scan
    probe = ROOT.parent / "probes"
    control = probe / "nes-input1190"
    base_scan = control / "series02"
    old = rows(base_scan / "returns0.txt")
    new = rows(scan / "returns0.txt")
    assert [r[0] for r in new] == list(range(905, 976))
    for a, b in zip(old, new, strict=True):
        assert a[:1] == b[:1] and a[2:7] == b[2:7], (a, b)
    assert digest(scan / "d1.hex") == digest(base_scan / "d1.hex")
    for name in ("journal0.txt", "journal1.txt"):
        assert checked_records(scan / name) == checked_records(base_scan / name), name
    assert rows(scan / "returns1.txt") == new
    t = rows(scan / "input-timing")
    assert len(t) == len(new)
    assert [r[0] for r in t] == [r[0] for r in new]
    assert all(r[0] == v[0] and r[-1] == v[1] for r,v in zip(t, new))
    phases = {}
    for n in ("phase1", "phase2"):
        ref = rows(control / "input-ok" / n / "events")
        cand = rows(normal / n / "events")
        fault = rows(recovery / n / "events")
        assert [r[0] for r in fault if r[8]] == [916, 917]
        assert all(r[8] == 0 for r in cand)
        for r in cand + fault:
            assert r[1] <= r[1]+r[6] <= r[1]+r[5] < r[2] < r[9] < r[3] and 225 <= r[4] <= 246
        a, b = measures(ref), measures(cand)
        # ENTRY waits for line 219/201. Even a start exactly at dot zero has
        # at most this much time before line 247 of that first VBlank.
        lead = {"phase1": 6, "phase2": 24}[n]
        first_window = (247 - (225-lead))*1364
        after_first = [r[0] for r in t[2:] if r[-2] > first_window]
        phases[n] = {"baseline_1190": a, "candidate": b, "recovery": measures(fault),
                     "first_246_window_upper_clocks": first_window,
                     "input_commit_after_first_window": len(after_first),
                     "max_line": max(r[4] for r in cand), "recovery_max_line": max(r[4] for r in fault),
                     "ack_gain_ms": (a["until_ack"]-b["until_ack"])*1000/CLOCK,
                     "joint_gain": b["vblanks"] < a["vblanks"] and b["until_ack"] < a["until_ack"],
                     "events_sha256": digest(normal / n / "events"),
                     "recovery_sha256": digest(recovery / n / "events")}
    results = {"queue": verified_log(unit / "unit.log", "PASS1191"),
               "snapshot": verified_log(unit / "snapshot.log", "PASS1190 superseded")}
    for name, marker in {"next_capture":"PASS1190", "cancel_queue":"PASS1190",
                         "damage_ring":"PASS1191", "guard5":"PASS1191 independent",
                         **{f"guard{i}":"PASS1187 guard" for i in range(1, 5)}}.items():
        results[name] = verified_log(guards / f"{name}.log", marker)
    results["stop_write"] = verified_log(stop / "stop_write.log", "PASS1191")
    warm = new[2:]
    input_change = [(b[1]+b[7])-(a[1]+a[7]) for a,b in zip(old[2:], warm, strict=True)]
    return {"control": "1190", "scope": "69 warm displays, 68 intervals, serialized input and recorded ROM competition",
            "capture_release_clocks": [min(r[1] for r in warm), max(r[1] for r in warm)],
            "returned_within_35102": sum(r[1] <= 35102 for r in warm),
            "input_d1_sha256": digest(scan / "d1.hex"), "journal_sha256": digest(scan / "journal0.txt"),
            "capture_timing_sha256": digest(scan / "input-timing"),
            "guards": results,
            "input_end_change_clocks": [min(input_change), max(input_change)],
            "input_commit_clocks": [min(r[-2] for r in t[2:]), max(r[-2] for r in t[2:])],
            "phases": phases, "quartus": quartus(fit)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("fit", "scan", "normal", "recovery", "unit", "stop", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--guards", type=Path)
    args = parser.parse_args()
    result = compare(args.fit, args.scan, args.normal, args.recovery, args.unit, args.stop, args.guards)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
