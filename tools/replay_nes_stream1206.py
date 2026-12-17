# SPDX-License-Identifier: MIT
"""Use FPGA-produced page/objects and measured slot issue delays in the 1205 receiver."""
import argparse
from pathlib import Path

from test_nes_stream1206 import collect
from replay_nes_residency1205 import run
from report_nes_lease1185 import BLANK, CLOCK, rows


class Stream:
    # First 6068 is the seal of generation 907. Later captures do not
    # drift with the variable-length processing of the preceding page.
    cadence=BLANK

    def __init__(self,args):
        self.prefix=args.rows
        self.deferred=args.defer
        self.frames,_=collect(args.capture)
        self.maps=(args.rtl/"pages.bin").read_bytes()
        self.objects=(args.rtl/"objects.bin").read_bytes()

    def schedule(self,wd,changes):
        ordered={g:[] for g in changes}
        self.drained={}
        with (wd/"prefix.txt").open("w") as fp:
            for g,t,addr,v,expect,end in rows(self.prefix/"ordered.txt"):
                if g<907:
                    continue
                at=(t*CLOCK+83999999)//84000000-self.frames[g][3][1]
                if addr==-1:
                    assert 0<at and len(ordered[g])==v<=128
                    self.drained[g]=at
                    continue
                assert v==expect
                u=(addr<<8)|v
                ordered[g].append((u,u,int(len(ordered[g])+1==len(changes[g]))))
                print(at,file=fp)
        for g,page in ordered.items():
            assert sorted(u for u,_,_ in page)==sorted(u for u,_,_ in changes[g])
        return ordered

    def tile_key(self,lead):
        return lead+100 if self.deferred else lead

    def prepare(self,pages,side,times):
        for i,(g,(_,page,objects,timing)) in enumerate(self.frames.items()):
            assert self.maps[4096*i:4096*(i+1)]==page==pages[g]
            assert self.objects[544*i:544*(i+1)]==objects==side[g][1]
            pages[g]=page
            side[g]=(side[g][0],objects,side[g][2])
            _,seal,done,*_=timing
            # Start both consumers no earlier than seal and previous ACK.
            # Deferred control first buffers every descriptor. Streaming
            # replay charges even the tail already hidden by a late ACK.
            duration=times[g][1]
            times[g][1]=(duration+done-seal if self.deferred else max(duration,done)-seal)
        return pages,side,times


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("capture","rtl","out","mesen"):
        p.add_argument(key,type=Path)
    p.add_argument("--rows",type=Path)
    p.add_argument("--defer",action="store_true")
    p.set_defaults(strides=[1],leads=[6,24],modes=[1],continuous=True,delay_ms=0)
    a=p.parse_args()
    run(a,Stream(a))
