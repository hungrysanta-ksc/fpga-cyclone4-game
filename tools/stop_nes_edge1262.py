# SPDX-License-Identifier: MIT
"""Exercise transient STOP on the shared register and stuck E1, then four DMA cuts."""
from pathlib import Path
import sys,json
from stop_nes_tail1256 import inject
from stop_nes_pace1254 import check
from build_nes_edge1262 import FAST,idle_code

def run(root,mesen,lead):
    src=root/f"edge/0-{lead}"
    code=idle_code()
    pcs=[FAST+code.rindex(bytes.fromhex(s)) for s in ("ca","ad0360")]
    snapshot={"if a==0x6003 then":"""if a==0x6003 then
 if idleStop then assert(not pulseSeen);pulseSeen=true;return 64 end"""}
    # If SS remains asserted indefinitely, STOP must still be observed
    # by the ordinary receiver after exactly 25 consecutive busy samples.
    stall={"if a==0x6003 then":"""if a==0x6003 then
 if idleStop then busyCount=(busyCount or 0)+1;assert(busyCount<=25);return 128 end""",
           "if a==0x6001 then":"""if a==0x6001 then
 if idleStop then assert(busyCount==25);return 128 end"""}
    out={8:inject(src,mesen,8)}
    out["idle"]=[check(src,mesen,pc,snapshot) for pc in pcs]
    out["busy"]=check(src,mesen,pcs[1],stall)
    for n in (0,1,7):out[n]=inject(src,mesen,n)
    (root/f"stop-{lead}.json").write_text(json.dumps(out))

if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
