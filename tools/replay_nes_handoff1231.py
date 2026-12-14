# SPDX-License-Identifier: MIT
"""Make the queue visible only after CS release and synchronization."""
import runpy,sys
import replay_nes_gap1228 as gap

if __name__=="__main__":
    late="--retry" in sys.argv
    # Match the second CS distance to the two DWT cutoffs (4300
    # ARM clocks = 1100 rounded master clocks), retaining the wider
    # retry window as a separate contention sensitivity control.
    gap.OFFSET=6200 if "--bounded" in sys.argv else 6400 if late else 5100
    sys.argv.extend(["--map","--length","--reuse"])
    runpy.run_module("replay_nes_lead1230",run_name="__main__")
