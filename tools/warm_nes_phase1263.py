# SPDX-License-Identifier: MIT
"""Apply the same added delay and controller hold to the 905/906 handoff."""
from warm_nes_edge1262 import warm,os,Path,sys,snapshot
from replay_nes_phase1263 import cart,contents,BASE,PAD,replace
from stop_nes_tail1256 import inject
import json

def stress(script,**kwargs):
    code=snapshot(clocked(script,**kwargs))
    code=replace(code,"rpc=function()","assert(#lag==97)\nlag[49]=lag[49]+8400\nrpc=function()")
    return replace(code,"checkedMem527(function(a,v)return 0 end,emu.callbackType.read,0x4218,0x4219)",
                   PAD.replace("HOLD","12"))

if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:3])
    if len(sys.argv)>3:
        lead=int(sys.argv[3])
        src=root/f"1262-{lead}-8400-12"
        cuts={n:inject(src,mesen,n) for n in (0,1,7,8)}
        (root/f"cuts-{lead}.json").write_text(json.dumps(cuts))
    else:
        os.environ.setdefault("NES_RESIDENCY_TIMEOUT","480")
        (root/"final").mkdir()
        clocked=warm.clocked
        warm.clocked=stress
        warm.run(root,mesen,profile_root=Path("../probes/nes-window1258"),
                 transform=lambda b:cart(contents(BASE[1262]/"fit01/inputs")))
