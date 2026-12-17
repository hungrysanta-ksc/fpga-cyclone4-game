# SPDX-License-Identifier: MIT
"""Schedule the second credit/descriptor poll after additional complete rows."""
import sys
from unittest.mock import patch
import stage_nes_joint1290 as prev
from stage_nes_joint1278 import once

ROOT=prev.ROOT.with_name("nes-window1292")

def make(name,mode):
    rows={"runs":15,"split":17,"late":18}[name]
    with patch.object(prev,"ROOT",ROOT):
        prev.make("runs",mode,dest1292=name)
    src=ROOT/name/"front/row/literal/paced/merge/B03"/mode/"link/src"
    f=src/"nes_planner211.c"
    s=once(f.read_text(),"g==defer1287+13",f"g==defer1287+{rows}")
    f.write_text(s)

if __name__=="__main__":make(*sys.argv[1:3])
