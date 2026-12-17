# SPDX-License-Identifier: MIT
"""Predict only the polling interval. Require the live edge to agree later."""
import sys
from pathlib import Path
import replay_nes_gap1228 as gap
from replay_nes_gap1228 import replay,service

ROOT=gap.P/"nes-window1229"


def predict(folder,lead):
    bench=gap.base.measurements(folder,lead)
    # Charge one cycle less per hit after the physical grants. The exact
    # arrival is checked against the preceding and successful reads in RTL.
    for row in bench.values():
        row[3]-=row[9]
    return bench


if __name__=="__main__":
    service.times=gap.times
    replay.receiver.Local.overlap=True
    replay.receiver.Local.gap_pair=True
    replay.receiver.Local.beam_first="--beam" in sys.argv
    if "--directory" in sys.argv:replay.measurements=predict
    if "--faults" in sys.argv:
        gap.exercise(Path(sys.argv[2]),Path(sys.argv[1]),gap.ROOT/"chain02")
    else:
        replay.replay(gap.ROOT/"chain02",Path(sys.argv[2]),Path(sys.argv[1]))
