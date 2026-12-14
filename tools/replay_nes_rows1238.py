# SPDX-License-Identifier: MIT
"""Feed earlier post-restore journal writes into the continuous Mesen test."""
from pathlib import Path
import runpy,sys,tempfile
import replay_nes_gap1228 as gap
from replay_nes_receipt1232 import windows,EARLY,RETRY,split,ROOT as CONTROL

ROOT=CONTROL.parent/"nes-window1238"


if __name__=="__main__":
    if "--permit" in sys.argv and "--compact" not in sys.argv:
        sys.exit("--permit requires --compact")
    if "--compact" in sys.argv:
        gap.replay.receiver.Local.compact_prefix=True
        gap.replay.receiver.Local.map_permit="--permit" in sys.argv
        ROOT=ROOT/"loop"
    gap.windows=windows
    # CS starts one clock before the nominal offset. Its 3399 clocks
    # end at offset+3398. Permit replay samples ready three clocks later.
    gap.OFFSET=(RETRY if "--retry" in sys.argv else EARLY)+(3401 if "--permit" in sys.argv else 3403)
    sys.argv.extend(["--map","--length","--reuse"])
    # Run the same phase-6 source in both phases. The report checks
    # production timing equality using the independent phase-24 log.
    run=gap.replay.replay
    with tempfile.TemporaryDirectory() as t:
        split(ROOT/("chain03" if "--retry" in sys.argv else "chain04"),Path(t),6)
        gap.replay.replay=lambda folder,mesen,out:run(Path(t),mesen,out,share=True)
        runpy.run_module("replay_nes_lead1230",run_name="__main__")
