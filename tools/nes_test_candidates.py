# SPDX-License-Identifier: MIT
"""Screen uninterrupted display intervals. Never infer physical FPS from replay."""
import argparse
import json
from pathlib import Path

MIN_FPS = 40
TARGET_FPS = 60


def screen(samples):
    """Each sample is (publication intervals, VBlanks), at nominal 60 Hz."""
    data = {}
    if not samples:
        raise ValueError("no complete display runs")
    for label, (intervals, blanks) in samples.items():
        if any(type(n) is not int for n in (intervals, blanks)) or not 0 < intervals <= blanks:
            raise ValueError(f"invalid display interval count in {label}")
        scaled = TARGET_FPS * intervals
        data[label] = dict(intervals=intervals, vblanks=blanks,
                           nominal_fps=round(scaled / blanks, 3),
                           passes=scaled >= MIN_FPS * blanks)
    return dict(runs=data,
                test_candidate=all(x["passes"] for x in data.values()),
                every_blank=all(x["intervals"] == x["vblanks"] for x in data.values()))


def publication_sample(events, *, screens=69, period=357368):
    """Read Mesen display events (generation, bank, ..., public, ACK, line, ...)."""
    if len(events) != screens or screens < 2:
        raise ValueError("incomplete replay")
    total = 0
    for i, row in enumerate(events):
        if len(row) < 9 or not (row[6] < row[7] and 225 <= row[8] <= 246):
            raise ValueError("invalid display or ACK")
        if i:
            prev = events[i-1]
            gap = (row[6] - prev[6] + period//2) // period
            if row[0] != prev[0]+1 or row[1] != 1-prev[1] or row[6] <= prev[7] or gap < 1:
                raise ValueError("skipped generation, repeated bank or unordered publication")
            total += gap
    return screens - 1, total


def check():
    assert screen({"a": (68, 102), "b": (68, 68)})["test_candidate"]
    assert not screen({"a": (68, 68), "b": (68, 103)})["test_candidate"]
    assert not screen({"a": (68, 69)})["every_blank"]
    # Displayed rate rounds up to 40.000. Admission uses exact integers.
    assert not screen({"a": (100001, 150002)})["test_candidate"]
    events = [[i, i%2, 0, 0, 0, 0, t, t+128, 226]
              for i in range(69) for t in [(i + i//2)*357368]]
    assert publication_sample(events) == (68, 102)
    events[-1][0] += 1
    try:
        publication_sample(events)
    except ValueError:
        pass
    else:
        raise AssertionError("gap in generations")
    for pair in ((0, 1), (68, 67), (68, 68.0)):
        try:
            screen({"bad": pair})
        except ValueError:
            continue
        raise AssertionError(pair)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blanks", type=int, nargs="*", help="sum per phase or run")
    parser.add_argument("--events", type=Path, nargs="+", help="raw Mesen event files")
    parser.add_argument("--screens", type=int, default=69)
    args = parser.parse_args()
    check()
    if bool(args.blanks) == bool(args.events):
        parser.error("supply VBlank totals or --events")
    samples = {i: (args.screens-1, n) for i, n in enumerate(args.blanks, 1)}
    for i, path in enumerate(args.events or [], 1):
        events = [list(map(int, row.split())) for row in path.read_text().splitlines()]
        samples[i] = publication_sample(events, screens=args.screens)
    print(json.dumps(screen(samples)))
