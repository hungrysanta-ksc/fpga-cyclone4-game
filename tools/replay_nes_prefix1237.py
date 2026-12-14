# SPDX-License-Identifier: MIT
"""Price queue visibility from the linked scroll CS, then replay the new history."""
import runpy,sys,tempfile
from pathlib import Path
import replay_nes_gap1228 as gap
from arm_nes_prefix1237 import ROOT,base,chain,predict,source


def main():
    mode="retry" if "--retry" in sys.argv else "normal"
    first=source(mode,6)
    bench=base.measurements(first,6)
    if "--miss" in sys.argv:
        from edge_nes_prefix1237 import missed
        pins={g:row[1:] for g,row in missed(mode,6).items()}
    else:
        pins=predict(mode,6)
    # 40-byte CS is 3399 master ticks. At +2 the live queue
    # already drives ready (972 retry, phase 6). Retain the +4
    # control for the independent early-miss sensitivity experiment.
    gap.OFFSET=3403 if "--miss" in sys.argv or "--late-visible" in sys.argv else 3401
    gap.windows=lambda:{g:bench[g][1]+row[4][1] for g,row in pins.items()}
    sys.argv.extend(["--map","--length","--reuse"])
    if "--feedback" in sys.argv:
        first=ROOT/first.name
    run=gap.replay.replay
    with tempfile.TemporaryDirectory() as t:
        chain.split(first,Path(t),6)
        gap.replay.replay=lambda folder,mesen,out:run(Path(t),mesen,out,share=True)
        runpy.run_module("replay_nes_lead1230",run_name="__main__")


if __name__=="__main__":
    main()
