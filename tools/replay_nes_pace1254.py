# SPDX-License-Identifier: MIT
"""Run the new firmware under the same two STOP epochs and direct clock origin."""
import sys,tempfile,shutil
from pathlib import Path
from replay_nes_verify1253 import OBSERVE,ROOT,W,prev,timing,replay,chain,schedule,cart,contents
from build_nes_verify1253 import optimize as previous
from build_nes_pace1254 import optimize

BASE=ROOT.parent/"nes-window1253"
AUDIT=OBSERVE+"""
emu.addMemoryCallback(function() trace("status") end,cb.read,0x6001,0x6001)
emu.addMemoryCallback(function() trace("permit") end,cb.read,0x41040d,0x41040d)
emu.addMemoryCallback(function() trace("tail") end,cb.exec,0x8030,0x8030)
"""

def run(dest,mesen,board,mode):
    base=cart(contents(BASE/"fit01/inputs"))
    image=cart(contents(board))
    assert image==optimize(base)
    dest.mkdir(exist_ok=True)
    if mode=="warm":
        original=prev.migration
        prev.migration=lambda stream:original(stream,lambda script:timing(script,ROOT,ROOT/"final"))
        sys.argv=[sys.argv[0],str(dest/"keys01"),str(mesen)]
        replay(lambda b:optimize(previous(b)))
        return
    assert mode in ("ref","fast","fault","match","body")
    for lead in (6,24):
        observer=AUDIT.replace("INJECT",str(mode not in ("ref","fast")).lower())
        if mode=="match":
            observer=observer.replace("0x2000 or 0x3ab3","0x3aab or 0x36dc")
        if mode=="body":
            observer=observer.replace("0x2000 or 0x3ab3","0x35cc or 0x3a1e")
        with tempfile.TemporaryDirectory() as tmp:
            wd=Path(tmp)/str(lead)
            try:
                chain(W/"cpu07",wd,mesen,lead,schedule(lead,"fast",ROOT,ROOT/"fat02"),
                      base if mode=="ref" else image,observer)
            finally:
                shutil.copytree(wd,dest/f"{mode}-{lead}")

if __name__=="__main__":
    run(*map(Path,sys.argv[1:4]),sys.argv[4])
