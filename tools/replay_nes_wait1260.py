# SPDX-License-Identifier: MIT
"""Repeat 1259 with the same 1258 input timings."""
from replay_nes_init1259 import (Path,sys,shutil,tempfile,OBSERVER,BEAM,AUDIT,chain,W,
                                 instrument,cart,contents,BASE,VRAM)
from build_nes_wait1260 import optimize

def run(folder,mesen,mode,lead):
    image=optimize(cart(contents(BASE.parent/"nes-window1259/fit01/inputs")),folder.name)
    fault=mode in ("fault","match","literal","short")
    audit=AUDIT.replace("INJECT",str(fault).lower())
    if mode=="match":
        audit=audit.replace("0x2000 or 0x3ab3","0x3aab or 0x36db")
    if mode=="literal":
        audit=audit.replace("0x2000 or 0x3ab3","0x2001 or 0x3002")
    if mode=="short":
        audit=audit.replace("0x2000 or 0x3ab3","0x2014 or 0x205d")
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
