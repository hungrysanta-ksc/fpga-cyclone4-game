# SPDX-License-Identifier: MIT
"""Use identical ARM schedules. $6003 is read-only ready/STOP, never a credit."""
from replay_nes_init1259 import (Path,sys,shutil,tempfile,OBSERVER,BEAM,AUDIT,chain,W,
                                  instrument,cart,contents,BASE,VRAM)
from build_nes_status1261 import optimize
from chain_nes_epoch1250 import replace

REF=BASE.parent/"nes-window1260"
ARM=BASE.parent/"nes-window1258"
SITES={"fault":(0x2000,0x3ab3),"match":(0x3aab,0x36db),"literal":(0x2001,0x3002),"short":(0x2014,0x205d)}

def snapshot(script):
    # STOP uses bit 6 and E1-in-flight uses bit 7. The ordinary schedule
    # has no STOP in this loop and only exposes an already accepted E1.
    return replace(script,"if a==0x6000 then rpc();", """if a==0x6003 then
  rpc();loaded()
  if packet then return 1 end
  if sent==0 and due and emu.getState().masterClock>=due-1963 then return 128 end
  return 0
 end
 if a==0x6000 then rpc();""")

def run(folder,mesen,mode,lead):
    image=optimize(cart(contents(REF/"fit01/inputs")))
    audit=AUDIT.replace("INJECT",str(mode in SITES).lower())
    if mode in SITES:
        a,b=SITES[mode]
        audit=replace(audit,"0x2000 or 0x3ab3",f"{a} or {b}")
    audit+='emu.addMemoryCallback(function() trace("joint") end,cb.read,0x6003,0x6003)\n'
    delay=1000 if mode=="1000" else 0
    event=instrument(lead,ARM/f"fast/sd{delay}","head")
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,lambda g,s:snapshot(event(g,s)),
                  image,OBSERVER+BEAM+audit+VRAM,timeout=360)
        finally:shutil.copytree(wd,folder/f"{mode}-{lead}")

if __name__=="__main__":
    for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],lead)
