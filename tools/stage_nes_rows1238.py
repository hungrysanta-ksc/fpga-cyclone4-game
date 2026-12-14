# SPDX-License-Identifier: MIT
"""Check all 216 early rows at COUNTS, keeping first-block ownership at 160."""
import sys
from pathlib import Path
from stage_nes_restore1235 import stage as previous,run,once


def stage(src,out):
    previous(src,out)
    text=once(out.read_text(),"start>=160","start>=216")
    out.write_text(once(text,"s->at[1]!=160","s->at[1]!=216"))
    rt=out.with_name("nes_native_runtime165.c")
    text=once(rt.read_text(),"226400u","223840u")
    rt.write_text(once(text,"59040 master ticks","~58400 master ticks"))


if __name__=="__main__":
    run(Path(sys.argv[1]),receiver_stage=stage)
