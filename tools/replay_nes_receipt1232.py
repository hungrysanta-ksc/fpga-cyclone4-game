# SPDX-License-Identifier: MIT
"""Bind queue visibility to the end of the scheduled scroll on the shared pins."""
import runpy,sys
import replay_nes_gap1228 as gap
from report_nes_handoff1231 import base,ROOT as CONTROL

ROOT=CONTROL.parent/"nes-window1232"
from pathlib import Path
import tempfile
from report_nes_chain1226 import split
FIRST=219000
RECEIPT=249600
EARLY=1792
RETRY=3072


def windows():
    bench=base.measurements(CONTROL/"chain04",6)
    return {g:x[1]+RECEIPT for g,x in bench.items()}


if __name__=="__main__":
    gap.windows=windows
    gap.OFFSET=(RETRY if "--retry" in sys.argv else EARLY)+3403
    sys.argv.extend(["--map","--length","--reuse"])
    if "--feedback" in sys.argv:
        # Reprice the SRAM writes displaced by the new input traffic.
        # Verify phase equality on the final pair of traces in the report.
        run=gap.replay.replay
        with tempfile.TemporaryDirectory() as t:
            split(ROOT/"chain03",Path(t),6)
            gap.replay.replay=lambda folder,mesen,out:run(Path(t),mesen,out,share=True)
            runpy.run_module("replay_nes_lead1230",run_name="__main__")
    else:
        runpy.run_module("replay_nes_lead1230",run_name="__main__")
