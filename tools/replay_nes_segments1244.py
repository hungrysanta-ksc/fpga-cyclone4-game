# SPDX-License-Identifier: MIT
"""Segment the E1 tile stream to retain the receiver and the $400800 view."""
import sys
from pathlib import Path
from replay_nes_restart1244 import Fast,prev
import struct

original=prev.full_packets


def segments(out,pages,side,needed):
    original(out,pages,side,needed)
    path=out/"arrivals.tsv"
    rows=[];token=0
    for line in path.read_text().splitlines():
        p,b=map(bytes.fromhex,line.split("\t"))
        if p[0]==1:i=0
        if p[0]==7:
            offset=int.from_bytes(p[10:12],"little")
            width=224
            parts=[]
            for pos in range(0,len(b),width):
                data=b[pos:pos+width]
                parts.append((p[:10]+struct.pack("<HHHI",offset+pos,4,len(data),token),data))
                token+=1
        else:parts=[(p,b)]
        for block,data in parts:
            rows.append((block[:2]+struct.pack("<H",i)+block[4:]).hex()+"\t"+data.hex()+"\n")
            i+=1
    path.write_text("".join(rows))

legacy=prev.fallback


def capture(out):
    legacy(out)
    path=out/"legacy.lua"
    s=prev.once(path.read_text(),"local MODE='normal'", """local MODE='normal'
local returned=assert(io.open(ROOT..'/receipts.bin','wb'))""")
    s=prev.once(s,"lastAck=string.char(table.unpack(ack));","lastAck=string.char(table.unpack(ack));returned:write(lastAck);returned:flush();")
    path.write_text(s)


if __name__=="__main__":
    prev.fallback=capture
    prev.full_packets=segments
    prev.run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:] or ["stop"],[6,24],Fast)
