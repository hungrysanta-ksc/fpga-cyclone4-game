# SPDX-License-Identifier: MIT
"""Preload a tile count before the beam test. Keep journal DMA mode across frames."""
import sys
from pathlib import Path
import replay_nes_gap1228 as gap
from replay_nes_gap1228 import replay,service

ROOT=gap.P/"nes-window1230"
PRIOR=gap.P/"nes-window1229"

if __name__=="__main__":
    service.times=gap.times
    stream=replay.receiver.Local
    stream.overlap=stream.gap_pair=stream.beam_first=True
    stream.reuse_pair="--reuse" in sys.argv
    stream.gate_map="--gate" in sys.argv
    stream.fixed_map="--map" in sys.argv
    stream.early_length="--length" in sys.argv
    stream.late_status="--before-address" not in sys.argv
    if "--late" in sys.argv:
        # Sensitivity control: force the first close poll to miss without
        # changing WRAM, generation, DMA lengths or the display program.
        observe=replay.measurements
        def delayed(folder,p):
            groups=observe(folder,p)
            for row in groups.values():
                if row[9] and row[10]:row[3]+=256
            return groups
        replay.measurements=delayed
    if "--stop-pair" in sys.argv:
        stream.stop_after_pair=True
        try:
            replay.replay(PRIOR/"chain01",Path(sys.argv[2]),Path(sys.argv[1]))
        except ValueError as e:
            if not str(e).endswith("CPU rejected 975"):raise
        else:raise AssertionError("STOP during OAM did not reject the pair")
    elif "--faults" in sys.argv:
        gap.exercise(Path(sys.argv[2]),Path(sys.argv[1]),PRIOR/"chain01")
    else:
        replay.replay(PRIOR/"chain01",Path(sys.argv[2]),Path(sys.argv[1]))
