# SPDX-License-Identifier: MIT
"""Reference idle-loop entry, DMC reads and split IRQ timing for six frames."""
from pathlib import Path
import sys
import trace_nes_ppu1221 as base

if __name__=="__main__":
    # Keep the boundary at line 240. Unlike an arbitrary PC, record the CPU
    # bus on both sides of the checkpoint, including idle-loop operands.
    base.LUA=(base.LUA.replace(">=229",">=186").replace("f==904","f==968")
              .replace("f>=905 and f<=975","f>=969 and f<=975")
              .replace("active<905","active<969"))
    base.main(*map(Path,sys.argv[1:]))
