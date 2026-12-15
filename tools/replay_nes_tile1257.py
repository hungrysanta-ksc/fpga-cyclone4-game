# SPDX-License-Identifier: MIT
"""Check cold tile eligibility, actual payload, receipt and beam on each drain."""
import sys,shutil,tempfile
from pathlib import Path
from replay_nes_tail1256 import BEAM,OLD,OBSERVER,W,chain,card,cart,contents,AUDIT
from build_nes_tile1257 import optimize
from chain_nes_epoch1250 import replace

BASE=OLD.parent/"nes-window1256"
CHECK="""assert(not tile532 and i<=tail and beam685 and beam685.frame==emu.getState().frameCount)
  assert(beam685.line>=225 and beam685.line<=(n<=384 and 252 or 243))
  assert(emu.getState().masterClock-beam685.clock<3*1364)
  log532('beam',beam685.line,beam685.h,n,beam685.clock)"""
TRACE="""
local function eligible()
 if word(0x1228)~=1 or word(0x1252)>=word(0x1250) then return end
 local s=emu.getState()
 if s['ppu.scanline']<225 then return end
 local head=word(0x1252)+0x4000
 local tail=word(0x1250)+0x4000-8
 log532('head',word(head),word(head+2),word(head+4),tail-head)
end
watch(eligible,emu.callbackType.exec,0x7e2e0e)
"""
def instrument(lead,folder,trial):
    base=card(lead,folder)
    def trace(g,s):
        s=base(g,s)
        line=next(l for l in s.splitlines() if "assert(not tile532 and i<=tail" in l)
        return replace(s,line,CHECK.replace("243","232") if trial=="sole" else CHECK)+TRACE
    return trace

def run(root,mesen,mode,lead,trial):
    image=cart(contents(BASE/"fit01/inputs"))
    if mode!="ref":image=optimize(image,trial)
    observer=OBSERVER+BEAM
    if mode=="fault":observer+=AUDIT.replace("INJECT","true")
    delay=1000 if mode=="1000" else 0
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,instrument(lead,OLD/f"fast/sd{delay}",trial),image,observer,timeout=360)
        finally:shutil.copytree(wd,root/f"{mode}-{lead}")

if __name__=="__main__":
    trial={"cpu01":"sole","cpu02":"later","cpu03":"head"}[Path(sys.argv[1]).name]
    for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],lead,trial)
