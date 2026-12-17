# SPDX-License-Identifier: MIT
"""Replay fixed 1258 ARM arrivals and verify all four initial VRAM regions."""
from replay_nes_gpio1258 import (Path,sys,shutil,tempfile,OBSERVER,BEAM,AUDIT,chain,W,
                                  instrument,cart,contents,BASE)
from build_nes_init1259 import optimize

VRAM="""
local vramFile=assert(io.open(BASE.."checked.log","w"))
local function inspect()
 if not started or migrating then return end
 local v=emu.memType.snesVideoRam
 for _,base in ipairs({0x5000,0x7000,0x9000,0xb000}) do
  for i=0,2047 do
   local expected=0
   if (base==0x7000 or base==0xb000) and i<64 then
    expected=i%2==0 and 0x40+(i>>1) or (base==0x7000 and 1 or 3)
   end
   local actual=emu.read(base+i,v)
   assert(actual==expected,string.format("init %x: %x vs %x",base+i,actual,expected))
  end
 end
 vramFile:write(epoch," ",now()," 8192\\n");vramFile:flush()
end
emu.addMemoryCallback(inspect,cb.exec,0x7e2189,0x7e2189)
"""
def run(folder,mesen,mode,lead):
    image=optimize(cart(contents(BASE/"fit01/inputs")),folder.name)
    fault=mode in ("fault","match","literal")
    audit=AUDIT.replace("INJECT",str(fault).lower())
    if mode=="match":
        audit=audit.replace("0x2000 or 0x3ab3","0x3aab or 0x36dc")
    if mode=="literal":
        audit=audit.replace("0x2000 or 0x3ab3","0x2001 or 0x3002")
    observer=OBSERVER+BEAM+audit+VRAM
    delay=1000 if mode=="1000" else 0
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,instrument(lead,BASE.parent/f"nes-window1258/fast/sd{delay}","head"),
                  image,observer,timeout=360)
        finally:shutil.copytree(wd,folder/f"{mode}-{lead}")

if __name__=="__main__":
    for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],lead)
