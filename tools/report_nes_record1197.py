# SPDX-License-Identifier: MIT
"""Bound record overlap using actual checker matches and complete E1 CRC acceptance."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

from report_nes_lease1185 import BLANK, digest, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("records", "series", "reference", "bounds", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    for name in ("d1.hex", "returns0.txt", "durations0", "journal0.txt"):
        assert digest(args.records/name) == digest(args.series/name), name
    groups = defaultdict(lambda: dict(matches=[], crcs=[]))
    for line in (args.records / "record-calendar0.txt").read_text().splitlines():
        fields = line.split()
        kind, gen = fields[:2]
        if kind == "start":
            continue
        if kind == "match":
            time, index, accepted, matched = map(int, fields[2:6])
            groups[int(gen)]["matches"].append((time, index, accepted, matched, int(fields[6], 16)))
        else:
            assert kind == "crc"
            groups[int(gen)]["crcs"].append(tuple(map(int, fields[2:])))
    durations = {g: ticks for g, ticks, reads, count in rows(args.records / "durations0")}
    journal = iter((args.records / "journal0.txt").read_text().splitlines())
    evidence = {}
    for header in journal:
        gen, ticks, reads, count = map(int, header.split())
        expected = [tuple(int(x,16) for x in next(journal).split()) for _ in range(count)]
        group = groups[gen]
        assert len(group["matches"]) == count
        assert sorted(m[1] for m in group["matches"]) == list(range(count))
        assert all(m[4] == expected[m[1]][0] == expected[m[1]][1] for m in group["matches"])
        ready = []
        for time, index, accepted, matched, value in group["matches"]:
            crc = next(t for t,n,closed in group["crcs"] if n > index)
            stable = max(time, crc) + 1  # Both writes become visible after the edge.
            assert stable <= ticks == durations[gen]
            ready.append(dict(index=index, match=time, crc=crc, stable=stable,
                              before_crc=time<crc, remaining_checker=ticks-stable))
        ready.sort(key=lambda r:r["index"])
        evidence[gen] = dict(duration=ticks, count=count,
            out_of_order=any(m[1]!=i for i,m in enumerate(group["matches"])),
            before_crc=sum(r["before_crc"] for r in ready),
            first_stable=min((r["stable"] for r in ready), default=ticks),
            last_stable=max((r["stable"] for r in ready), default=ticks),
            records=ready if gen==975 else None)
    phases = {}
    for phase in ("phase1", "phase2"):
        control = rows(args.reference/phase/"events")
        results = {}
        for case in ("advance-5986-5986", "advance-27222-27222", "advance-32768-27222"):
            current = rows(args.bounds/case/phase/"events")
            assert current[:-1] == control[:-1]
            assert len(current) == len(control) == 69
            results[case] = dict(
                previous_VBlank=control[-1][2]-current[-1][2] > BLANK//2,
                publish_line=current[-1][4],
                interval_sum=round((current[-1][2]-current[0][2])/BLANK),
                final_65816_ACK_gain=control[-1][3]-current[-1][3],
                events_sha256=digest(args.bounds/case/phase/"events"))
        phases[phase] = results
    report = dict(
        early_consumer_implemented=False,
        early_consumer_STOP_recovery_tested=False,
        scope="Instrumentation of unchanged 1194 FPGA used by 1196. Record times are 12 ns testbench checker clocks relative to recorded output origin, matching write_schedule's conversion. Bounds shift final readiness and tiles together, retain actual 1196 CPU instructions, and freeze the first 68 screens. They are optimistic sensitivity tests, not an implemented streaming consumer or live FPS.",
        trace_sha256=digest(args.records/"record-calendar0.txt"),
        source_return_raw_clocks=[min(r[-1] for r in rows(args.records/"input-timing") if r[0]>=907),
                                  max(r[-1] for r in rows(args.records/"input-timing") if r[0]>=907)],
        out_of_order_frames=sum(v["out_of_order"] for v in evidence.values()),
        before_crc_records=sum(v["before_crc"] for v in evidence.values()),
        frames=evidence, phases=phases)
    args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
