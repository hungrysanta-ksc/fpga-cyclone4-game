# SPDX-License-Identifier: MIT
"""Compare compact DMA-list construction at the fixed 1195 capture epochs."""
import argparse
import json
from pathlib import Path

from build_nes_cart1186 import list_routine
from report_nes_consumer1193 import collect, comparison
from report_nes_dma1191 import read_dma
from report_nes_lease1185 import BLANK, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "candidate", "recovery", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    report = dict(
        scope="Linked 1195 ARM at CPI3 with measured 1194 RTL offers and continuous Mesen 65816 execution. Fixed captures for normal comparison. STOP recovery uses the next admissible capture.",
        routine_bytes=dict(reference=len(list_routine()), candidate=len(list_routine(True))),
        source_return="Unchanged 1194 RTL. Previously measured maximum 5055 raw clocks under 128-binding contention, deadline 35102. No new RTL execution.",
        phases={})
    for phase in ("phase1", "phase2"):
        old_path, new_path, stop_path = (p / phase for p in
                                       (args.reference, args.candidate, args.recovery))
        old, new, stop = map(collect, (old_path, new_path, stop_path))
        change = comparison(old, new)
        assert change["identical_source_epochs"] == 69
        assert old["first_master"] == new["first_master"]
        assert stop["cold_full"] == [916, 917]
        assert max(new["public_lines"] + stop["public_lines"]) <= 246
        for name in ("readback.txt", "board_bus.txt", "sides.txt"):
            assert digest(old_path / name) == digest(new_path / name), name
        old_dma, _ = read_dma(old_path / "dma-events")
        new_dma, _ = read_dma(new_path / "dma-events")
        for gen in range(907, 976):
            assert [(d["kind"], d["bytes"]) for d in old_dma[gen]] == [
                (d["kind"], d["bytes"]) for d in new_dma[gen]]
        cutoff = old["g975"]["preceding_246_end_bracket"]
        sample = new["g975"]
        change["975_previous_246_met"] = sample["publish"] <= cutoff[1]
        change["975_public_VBlank_gain"] = round(
            (old["g975"]["publish"] - sample["publish"]) / BLANK)
        for item in (old, new, stop):
            del item["captures"], item["publications"]
        report["phases"][phase] = dict(control=old, candidate=new, stop=stop, change=change)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
