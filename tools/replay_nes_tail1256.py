# SPDX-License-Identifier: MIT
"""Compare the guarded recovery tail against the same ARM CMD17 timeline."""
import sys,shutil,tempfile
from pathlib import Path
from replay_nes_card1255 import OBSERVER,W,ROOT,chain,card,cart,contents
from build_nes_tail1256 import optimize
from replay_nes_pace1254 import AUDIT

OLD=ROOT.parent/"nes-window1255"
BEAM="""
local stamps=assert(io.open(BASE.."beam.log","w"))
local function beam(k)
 if not started or migrating then return end
 local s=emu.getState()
 stamps:write(epoch," ",k," ",now()," ",s["ppu.scanline"]," ",s.frameCount," ",s["memoryManager.hClock"] or -1,"\\n")
 stamps:flush()
end
for _,at in ipairs({0x2c1a,0x2daf,0x2dc5,0x2ddf,0x2df3,0x2c55,0x2ce4,0x2d2c}) do
 emu.addMemoryCallback(function() beam(at) end,cb.exec,0x7e0000+at,0x7e0000+at)
end
"""

def run(root,mesen,mode,lead):
    image=optimize(cart(contents(OLD/"fit01/inputs")),control=mode=="control")
    if mode=="control":mode="0"
    observer=OBSERVER+BEAM
    if mode=="fault":observer+=AUDIT.replace("INJECT","true")
    delay=1000 if mode=="1000" else 0
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,card(lead,OLD/f"fast/sd{delay}"),image,observer,timeout=360)
        finally:shutil.copytree(wd,root/f"{mode}-{lead}")

if __name__=="__main__":
    for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],lead)
