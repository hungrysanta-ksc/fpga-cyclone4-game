# SPDX-License-Identifier: MIT
"""Compare coupled 1200 raw and 1201 with fixed and earliest legal captures."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from report_nes_lease1185 import BLANK, CLOCK, digest, rows
from replay_nes_overlap1192 import raw
from report_nes_consumer1194 import input_frames


def series(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def milliseconds(ticks):
    return round(1000 * ticks / CLOCK, 4)


def summarize(ticks):
    return dict(min_ms=milliseconds(min(ticks)), median_ms=milliseconds(median(ticks)),
                max_ms=milliseconds(max(ticks)), over_one_vblank=sum(t > BLANK for t in ticks))


def measure(folder, staged):
    frames = input_frames(folder, streaming=True)
    returns = [v["physical_source_return"] for v in frames.values()]
    assert len(returns) == 69 and 0 < min(returns) <= max(returns) <= raw(35102)
    events = rows(folder / "events")
    calendar = rows(folder / "input-calendar")
    trace = series(folder / "arm-timeline.jsonl")
    assert [e[0] for e in events] == list(range(907, 976))
    assert all(225 <= e[4] <= 246 and e[2] < e[3] and not e[8] for e in events)
    assert trace[-1]["reply"]["last_history_retired"]
    costs = {name: [] for name in ("commit_to_first_output", "output_to_checked",
                                   "input_to_commit", "checked_to_display", "output_cpu_busy")}
    max_skew = 0
    for e, c, t, nxt, generated in zip(events, calendar, trace[:-1], trace[1:], staged, strict=True):
        r = t["reply"]
        i = e[0] - 907
        assert e[2] < e[9] < e[3] and e[1] == c[1]
        if i:
            assert c[3] >= calendar[i-1][4] + raw(16385)
        if i >= 2:
            assert c[3] >= max(calendar[i-1][5], calendar[i-2][14])
        assert e[0] == c[0] == r["gen"] == generated["gen"]
        assert r["first_input"] <= r["commit_d2"] <= r["first_output"] == c[13]
        assert r["exit_clock"] <= nxt["request"]["start"] and c[14] <= e[2]
        assert r["exit_clock"] <= e[3]
        live, replay = r["output_events"], generated["events"]
        assert [x[:2] for x in live] == [x[:2] for x in replay]
        for a, b in zip(live, replay):
            for k in (2, 3):
                max_skew = max(max_skew, abs((a[k]-live[0][2])-(b[k]-replay[0][2])))
        costs["commit_to_first_output"].append(c[13]-r["commit_d2"])
        costs["input_to_commit"].append(r["commit_d2"]-r["first_input"])
        costs["output_to_checked"].append(c[14]-c[13])
        costs["checked_to_display"].append(e[2]-c[14])
        costs["output_cpu_busy"].append(r["exit_clock"]-r["planner_start"])
    assert max_skew <= 1
    gaps = [round((b[2]-a[2])/BLANK) for a,b in zip(events, events[1:])]
    assert min(gaps) >= 1
    duration = events[-1][2] - events[0][2]
    captures = [r[2] for r in calendar]
    return dict(intervals=len(gaps), vblanks=sum(gaps), histogram=dict(sorted(Counter(gaps).items())),
                replay_hz=round(len(gaps)*CLOCK/duration, 3), last_interval=gaps[-1],
                final_ack=events[-1][3], final_arm_e0=trace[-1]["reply"]["e0"],
                max_source_return_snes_clocks=max(returns),
                latest_line=max(e[4] for e in events), max_spi_skew=max_skew,
                stages={key:summarize(values) for key,values in costs.items()},
                events_sha256=digest(folder/"events"),
                calendar_sha256=digest(folder/"input-calendar")), captures


def report(work):
    probes = work.parent
    base, slot = probes/"nes-bridge1200", probes/"nes-slot1201"
    schedules = [series(d/"schedule.jsonl") for d in (base/"raw02",slot/"arm")]
    result = dict(stage=1202, clock=CLOCK, blank_clocks=BLANK,
                  scope="Recorded sequence 907-975, 84 MHz M4 at CPI 3. Input may overlap the preceding display. Stage medians are not additive. Fixed and earliest grids are separate replays.",
                  phases={})
    for phase in ("phase1","phase2"):
        comparisons = {}
        for name, folders in (("fixed",(base/"exact-raw",slot/"normal")),
                              ("earliest",(work/"free1200",work/"free1201"))):
            runs = [measure(folder/phase, schedule) for folder,schedule in zip(folders,schedules)]
            (old, grid_a), (new, grid_b) = runs
            assert grid_a[0] == grid_b[0]
            if name == "fixed":
                assert grid_a == grid_b
            comparisons[name] = dict(raw1200=old, slot1201=new,
                same_capture_count=sum(a==b for a,b in zip(grid_a,grid_b)),
                cpu_ack_gain_ms=milliseconds(old["final_ack"]-new["final_ack"]),
                arm_ack_gain_ms=milliseconds(old["final_arm_e0"]-new["final_arm_e0"]))
        result["phases"][phase] = comparisons
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(report(args.work.resolve()), indent=2)+"\n", encoding="utf-8")
