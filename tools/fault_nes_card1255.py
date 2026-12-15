# SPDX-License-Identifier: MIT
"""Retest idle STOP and corrupt the first and last WRAM bytes on the new ROM."""
import json,sys,tempfile,shutil
from pathlib import Path
from stop_nes_pace1254 import check,IDLE,idle
from replay_nes_pace1254 import AUDIT
from replay_nes_card1255 import card,chain,W,cart,contents

def run(root,mesen):
    pcs=[IDLE+i for i,v in enumerate(idle()) if v==0xca]
    assert len(pcs)==2
    results={}
    image=cart(contents(root/"fit01/inputs"))
    for lead in (6,24):
        src=root/f"fast/cpu02/0-{lead}"
        assert (src/"test.sfc").read_bytes()==image
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"idle"
            shutil.copytree(src,d)
            script=d/"test.lua"
            script.write_text(script.read_text()+AUDIT.replace("INJECT","false"))
            results[lead]=[check(d,mesen,pc) for pc in pcs]
        with tempfile.TemporaryDirectory() as tmp:
            wd=Path(tmp)/str(lead)
            try:
                chain(W/"cpu07",wd,mesen,lead,card(lead,root/"fast/sd0"),image,
                      AUDIT.replace("INJECT","true"),timeout=360)
            finally:shutil.copytree(wd,root/f"fault-{lead}")
    (root/"idle-stop.json").write_text(json.dumps(results))

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
