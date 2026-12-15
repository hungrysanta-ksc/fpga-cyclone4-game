# SPDX-License-Identifier: MIT
"""Keep the 1257 DMA checks. Replay corresponding ARM CMD17 schedules."""
from replay_nes_tile1257 import (Path,sys,shutil,tempfile,OBSERVER,BEAM,AUDIT,chain,W,
                                 instrument,cart,contents,OLD)
from build_nes_gpio1258 import pace

BASE=OLD.parent/'nes-window1257'

def run(root,mesen,mode,lead):
    image=cart(contents(BASE/"fit01/inputs"))
    if root.name=="paced":image=pace(image)
    observer=OBSERVER+BEAM
    if mode=="fault":observer+=AUDIT.replace("INJECT","true")
    delay=1000 if mode=="1000" else 0
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:
            chain(W/"cpu07",wd,mesen,lead,instrument(lead,root.parent/f"fast/sd{delay}","head"),
                  image,observer,timeout=360)
        finally:shutil.copytree(wd,root/f"{mode}-{lead}")

if __name__=="__main__":
    for lead in map(int,sys.argv[4:]):run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],lead)
