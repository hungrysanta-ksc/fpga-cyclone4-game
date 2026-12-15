# SPDX-License-Identifier: MIT
"""Serial card service after D2, charged once per actual CMD17 before BEGIN."""
import json,math,re,shutil,sys,tempfile
from pathlib import Path
from replay_nes_pace1254 import chain,cart,contents,W,ROOT,schedule
from schedule_nes_overlap1251 import HZ
from chain_nes_epoch1250 import replace

BASE=ROOT.parent/"nes-window1254"
OBSERVER="""
local reads,got={0,0},{}
local audit55=assert(io.open(BASE.."read.log","w"))
emu.addMemoryCallback(function()
 if started and not got[epoch] then reads[epoch]=reads[epoch]+1 end
end,cb.read,0x6000,0x6000)
emu.addMemoryCallback(function()
 if started and not got[epoch] then
  got[epoch]=true
  audit55:write(epoch," ",reads[epoch]," ",now(),"\\n")
  audit55:flush()
 end
end,cb.read,0x400000,0x400000)
"""

def card(lead,folder):
    counts=json.loads((folder/"arm.json").read_text())
    reads=json.loads((folder/"reads.json").read_text())
    base=schedule(lead,"fast",ROOT,folder)
    def timed(g,s):
        s=base(g,s)
        trace=json.loads((folder/f"fast/trace{g}.json").read_text())
        original=re.search(r"local lag=\{([^}]+)\}",s)[1]
        lag=list(map(int,original.split(",")))
        for j in (0,1):
            row=0 if j==0 else len(lag)//2
            idx=(100 if g==972 else 0)+row
            cmd=[t for i,_,t in reads if i==idx]
            last=max(t for frame,op,n,t in trace if frame==g+j)
            assert len(cmd)==counts["sector_calls"][str(idx)] and min(cmd)>last
            lag[row]+=math.ceil(len(cmd)*(28*counts["delay_us"]+counts["pin_insns"])*HZ/28000000)
        return replace(s,original,",".join(map(str,lag)))
    return timed

def run(root,mesen,delay,board,tag):
    image=cart(contents(board))
    folder=root/f"sd{delay}"
    dest=root/tag
    dest.mkdir(exist_ok=True)
    for lead in (6,24):
        with tempfile.TemporaryDirectory() as tmp:
            wd=Path(tmp)/str(lead)
            try:
                chain(W/"cpu07",wd,mesen,lead,card(lead,folder),image,OBSERVER,timeout=360)
            finally:shutil.copytree(wd,dest/f"{delay}-{lead}")

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),Path(sys.argv[4]),sys.argv[5])
