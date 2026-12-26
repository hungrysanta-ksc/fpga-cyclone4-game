# SPDX-License-Identifier: MIT
"""Recount distinct KURO7 60 s hardware runs without ROMs, saves or build trees."""
import json
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[1] / "analysis"
EDITIONS = (1368, *range(1370, 1408), 1411, 1412)


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def records(edition):
    # Later reports can include a previous edition as a reference.
    # Read only the edition named in the file, once.
    doc = json.loads((DATA / f"nes-hardware{edition}.json").read_bytes())
    return doc.get(str(edition), doc)["runs"]


def summarize():
    seen = set()
    table = {}
    for edition in EDITIONS:
        runs = records(edition)
        for row in runs:
            digest = row["raw_sha256"]["frame"]
            key = (edition, row["suffix"])
            require(digest not in seen, ("duplicate frame log", key))
            seen.add(digest)
            require(row["edition"] == edition and row["crc"] == "23602799", key)
            require(row["id"] == "a0" and row["stop"] and row["base"], key)
            require(row["menu"] == "PREPARED_RESET_HELD", key)
            require(60000 <= row["display_span_ms"] < 65000, key)
            cadence = row["cadence"]
            require(not cadence["truncated"], key)
            require(cadence["intervals"] == row["session_frames"] - 1, key)
            require(abs(row["first60_fps"] - row["session_frames"] / 60) <= 0.00001, key)
        table[edition] = {
            "runs": len(runs),
            "frames": sum(r["session_frames"] for r in runs),
            "fps": mean(r["session_frames"] for r in runs) / 60,
            "over70": mean(r["cadence"]["over70"] for r in runs),
            "max_ms": mean(r["cadence"]["max_ms"] for r in runs),
        }
    return table


if __name__ == "__main__":
    data = summarize()
    print("edition runs   ACKs    FPS  mean_max_ms  mean_count_over70ms")
    for i, v in data.items():
        print(f"{i:7} {v['runs']:4} {v['frames']:6} {v['fps']:6.3f}"
              f" {v['max_ms']:12.2f} {v['over70']:19.2f}")
    print(len(data), "editions,", sum(v["runs"] for v in data.values()), "runs,",
          sum(v["frames"] for v in data.values()), "display acknowledgements")
