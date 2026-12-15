# SPDX-License-Identifier: MIT
"""Reconsume the FPGA bus capture. Pace each E1 after the prior CPU receipt."""
from pathlib import Path
import json
import math
import sys
from arm_nes_restart1244 import execute
import replay_nes_segments1244 as split


def schedule(arm, bus):
    busy=bytes.fromhex((bus/"busy.txt").read_text())
    assert busy[2:7]==bytes([1,0,1,0,0])
    def feedback():
        return [bytes.fromhex(line) for line in (bus/"feedback.txt").read_text().splitlines()]
    execute(arm,feedback(),"timeout",busy=busy)
    held,_=execute(arm,feedback(),busy=busy)
    assert held[5:7605]==[bytes([224])+bytes(19)]*7600
    assert 7600*20*8*21477272/2625000>9530000
    ticks=[]
    wire,_=execute(arm,feedback(),cycles=ticks)
    assert wire==held[:5]+held[7605:] and len(ticks)==len(wire)==228
    delays=[]
    for i in range(4,len(ticks),2):
        op,n,c=ticks[i]
        assert op==225 and ticks[i-1][:2]==(224,20)
        # From the preceding retirement allow a whole stale status transfer,
        # its processing time, a valid E0, then the new E1. 3 CPI sensitivity.
        extra=ticks[2][2]-ticks[1][2] if i==4 else ticks[6][2]-ticks[5][2]
        cost=c-ticks[i-1][2]+extra
        delays.append(math.ceil(21477272*((n+40)*8/2625000+cost*3/84000000)))
    return delays


def check(out,mesen,arm,bus):
    clocks=schedule(arm,bus)
    original=split.prev.prepare
    def prepare(wd,*args):
        original(wd,*args)
        path=wd/"arrivals.tsv"
        direct=(bus/"egress.tsv").read_text()
        assert path.read_text()==direct
        path.write_text(direct)
        f=wd/"legacy.lua"
        s=split.prev.once(f.read_text(),"local due,bulk=nil,0",
            "local lag={"+",".join(map(str,clocks))+"}\nlocal due,bulk=nil,0")
        s=split.prev.once(s," if not due then due=t+2000 end", """ if sent~=retired then return end
 if sent==#lag then TOTAL=sent;return end
 if not due then due=(retiredAt[sent] or t)+lag[sent+1] end""")
        s=split.prev.once(s," due=t+math.ceil((#p+1)*bytesToClock)"," due=nil")
        f.write_text(s)
    split.prev.prepare=prepare
    split.prev.fallback=split.capture
    split.prev.full_packets=split.segments
    split.prev.run(out,mesen,["stop","limit","mirror","map"],[6,24],split.Fast)
    (out/"delay.json").write_text(json.dumps(clocks))


if __name__=="__main__":
    check(*map(Path,sys.argv[1:5]))
