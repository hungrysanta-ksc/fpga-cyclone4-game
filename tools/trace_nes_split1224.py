# SPDX-License-Identifier: MIT
"""Read the reference CPU bus around the HUD split, without overriding reads."""
from pathlib import Path
import sys
import trace_nes_ppu1221 as base

if __name__=="__main__":
    base.LUA=(base.LUA.replace(">=229",">=186").replace("f==904","f==969")
              .replace("f>=905 and f<=975","f==970").replace("f==976","f==971")
              .replace("if active<905 or active>975 then return end","if active~=970 then return end"))
    base.main(*map(Path,sys.argv[1:]))
