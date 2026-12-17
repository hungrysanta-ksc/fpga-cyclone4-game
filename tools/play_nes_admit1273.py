# SPDX-License-Identifier: MIT
"""Observe actual scanline checks between the map receipt and the final ACK."""
import play_nes_receipt1271 as reader
from pathlib import Path
import sys

def play(root,mesen):
    base=reader.LUA
    try:
        reader.LUA=base.replace('local echo=0','''local echo=0
local count=0
hook(op.exec,0xa39d,0xa39d,function(a)
 count=count+1
 if count==1 or count%256==0 then trace("branch",count) end
end)''')
        for count in (0,1):
            for lose in range(2+count):
                reader.play(root,mesen,count,lose)
            lines=(root/f"map-{count}-0.txt").read_text().splitlines()
            branches=sum(" branch " in row for row in lines)
            # A map DMA has its own wait before the OAM wait.
            assert branches==1 if count else branches>1
            first,last=[int(row.split()[0]) for row in [lines[0],lines[-1]]]
            assert last-first>300000
    finally:reader.LUA=base

if __name__=="__main__":play(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
