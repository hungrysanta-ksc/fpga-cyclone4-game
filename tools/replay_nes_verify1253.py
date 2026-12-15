# SPDX-License-Identifier: MIT
"""Compare STOP boot, corrupt warm WRAM, and run the same 69 direct frames."""
import sys,shutil,tempfile
from pathlib import Path
from build_nes_verify1253 import optimize,cart,contents
from fat_nes_reuse1252 import ROOT
from schedule_nes_overlap1251 import chain,schedule,W
from warm_nes_overlap1251 import timing,prev
from replay_nes_handoff1248 import replay

OBSERVE="""
local initLog=assert(io.open(BASE.."init.log","w"))
local consumed={}
local function trace(k,v)
 if not started or consumed[epoch] then return end
 initLog:write(epoch," ",now()," ",k," ",v or 0,"\\n")
 initLog:flush()
 if k=="first" then consumed[epoch]=true end
end
for _,pc in ipairs({0x8000,0x9b00,0x9b60,0x7e2000,0x7e200a,0x7e2115,0x7e2180,
                    0x7e2183,0x7e2186,0x7e2189,0x7e2190,0x7e219c}) do
 emu.addMemoryCallback(function()
  if pc==0x9b00 and INJECT then
   local pos=epoch==1 and 0x2000 or 0x3ab3
   emu.write(pos,emu.read(pos,mt.snesWorkRam)~1,mt.snesWorkRam)
   trace("damage",pos)
  end
  trace(string.format("%x",pc))
 end,cb.exec,pc,pc)
end
emu.addMemoryCallback(function(_,v) trace("dma",v) end,cb.write,0x420b,0x420b)
emu.addMemoryCallback(function() trace("poll") end,cb.read,0x6000,0x6000)
emu.addMemoryCallback(function() trace("first") end,cb.read,0x400000,0x400000)
"""

def run(dest,mesen,board,mode):
    baseline=cart(contents(ROOT.parent/"nes-window1248/fit02/inputs"))
    image=cart(contents(board))
    assert image==optimize(baseline)
    dest.mkdir(exist_ok=True)
    if mode=="warm":
        original=prev.migration
        prev.migration=lambda stream:original(stream,lambda script:timing(script,ROOT,ROOT/"final"))
        sys.argv=[sys.argv[0],str(dest/"keys01"),str(mesen)]
        replay(optimize)
        return
    assert mode in ("ref","fast","fault","match")
    for lead in (6,24):
        observer=OBSERVE.replace("INJECT",str(mode in ("fault","match")).lower())
        if mode=="match":
            # Last high byte of a two-byte match, then byte 17 of an odd one.
            observer=observer.replace("0x2000 or 0x3ab3","0x3aab or 0x36dc")
        with tempfile.TemporaryDirectory() as tmp:
            wd=Path(tmp)/str(lead)
            try:
                chain(W/"cpu07",wd,mesen,lead,schedule(lead,"fast",ROOT,ROOT/"fat02"),
                      baseline if mode=="ref" else image,
                      observer)
            finally:
                shutil.copytree(wd,dest/f"{mode}-{lead}")

if __name__=="__main__":
    run(*map(Path,sys.argv[1:4]),sys.argv[4])
