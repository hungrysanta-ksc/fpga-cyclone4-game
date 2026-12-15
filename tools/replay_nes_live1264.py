# SPDX-License-Identifier: MIT
"""Apply the linked driver instruction trace and add the observer's SPI bytes once."""
from replay_nes_phase1263 import (Path,sys,tempfile,shutil,BASE,cart,contents,OBSERVER,BEAM,AUDIT,
    VRAM,chain,W,instrument,snapshot,replace,PAD,PORTS)
from schedule_nes_overlap1251 import HZ
import math,json,re
from collections import Counter

def profile(root,lead):return root/("pin210000" if lead==6 else "pin630000")

def timing(src,lead,g,code):
    code=instrument(lead,src,"head")(g,code)
    extra=Counter(i for i,op,t in json.loads((src/"observer.json").read_text()))
    raw=re.search(r"local lag=\{([^}]+)\}",code)[1]
    lag=list(map(int,raw.split(",")))
    base=0 if g==970 else 100
    for j in range(len(lag)):
        lag[j]+=math.ceil(HZ*8*8*extra[base+j]/2625000)
    return replace(code,raw,",".join(map(str,lag)))

def run(root,mesen,v,lead,hold):
    dest=root/f"{v}-{lead}-0-{hold}"
    assert not dest.exists()
    image=cart(contents(BASE[v]/"fit01/inputs"))
    audit=AUDIT.replace("INJECT","false")
    audit+='emu.addMemoryCallback(function() trace("joint") end,cb.read,0x6003,0x6003)\n'
    def timed(g,s):
        code=snapshot(timing(profile(root,lead),lead,g,s))
        if g==970:
            code=replace(code,"checkedMem527(function(a,v)return 0 end,emu.callbackType.read,0x4218,0x4219)",PAD.replace("HOLD",str(hold)))
        return replace(code,'log528("dma",dmaLength)',PORTS)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/str(lead)
        try:chain(W/"cpu07",wd,mesen,lead,timed,image,OBSERVER+BEAM+audit+VRAM,timeout=360)
        finally:shutil.copytree(wd,dest)

if __name__=="__main__":
    for hold in map(int,sys.argv[5:]):
        run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),hold)
