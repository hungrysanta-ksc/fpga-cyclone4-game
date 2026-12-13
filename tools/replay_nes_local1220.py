# SPDX-License-Identifier: MIT
"""Inject the measured aperture-ready time into the 1218 primed receiver."""
from argparse import Namespace
from pathlib import Path
import sys
from replay_nes_service1218 import Queue,P,run,rows,traces
from replay_nes_residency1205 import supply

W=P/"nes-window1220"
RTL=P/"nes-window1215/rtl01"


class Local(Queue):
    prime=True
    fast_side=True
    paired_side=True

    def tile_key(self,lead):
        self.lead=lead
        return lead

    def prepare(self,pages,side,times):
        phase=W/self.test/f"source{self.mode}-{self.lead}.txt"
        data,_=supply(RTL/f"tiles{self.lead}-1.txt",1)
        measured=rows(phase)
        assert len(measured)==71
        for g,n,length,first,last,ready,reads,traffic in measured:
            assert len(data[g])==n and sum(len(buf) for _,_,buf in data[g])==length
            times[g][1]=ready
        return super().prepare(pages,side,times)


if __name__=="__main__":
    test,mode,out,mesen=sys.argv[1:]
    args=Namespace(out=Path(out),mesen=Path(mesen),rows=W/"cap01",
                   capture=P/"nes-window1219/timed01",rtl=RTL,
                   fast_blank=True,echo_registers=True,strides=[1],leads=[6,24],
                   modes=[1],continuous=True,delay_ms=0,defer=False)
    stream=Local(args)
    stream.mode=mode
    stream.test=test
    run(args,stream)
    traces(args.out,stream.log)
