# SPDX-License-Identifier: MIT
"""Run the scroll consumer and the display loop in one continuous 65816 ROM."""
from pathlib import Path
import struct
import re
import sys
import shutil
from argparse import Namespace
from replay_nes_window1207 import Window, run, traces, rows, P
from test_nes_service1217 import ROOT as BASE, packets, TB, pace, ELF

ROOT=P/"nes-window1218"
CPU=P/"nes-window1216/cpu02"
SLOT=3


def times():
    # Freeze the original capture clock and the linked sender's first slot.
    log=(BASE/"cap01/capture.log").read_text()
    origin=int(re.search(r"BEGIN1214 907 (\d+)",log)[1])+305881
    return {int(g):int(t)+3082-origin for g,t in
            re.findall(r"SERVICE1217 (\d+) 40 (\d+) \d+",log)}


class Queue(Window):
    def service(self,c,require):
        m=c.absolute
        c.label("wait_packet")
        m(0xad,0x6001)
        require(0xf0,"queue_live")
        m(0xad,0x6000)
        c.branch(0xf0,"wait_packet")
        c.emit(0xc2,0x20)
        m(0xad,0x6004)
        m(0xc9,37)
        require(0xf0,"length")
        # The head is immutable until $601c. Check the committed WRAM
        # copy against a second cartridge read, including the last byte.
        for i in range(0,37,2):
            if i==36:
                c.emit(0xe2,0x20)
            c.long(0xaf,0x400000+i)
            m(0x8d,0x1000+i)
            c.long(0xaf,0x400000+i)
            m(0xcd,0x1000+i)
            require(0xf0,"copied"+str(i))
        c.emit(0xc2,0x20)
        for i,val in ((0,0x502),(4,None),(6,0),(8,None),(10,0),(12,21),(14,0)):
            m(0xad,0x1000+i)
            if val is None:
                c.emit(0xc5,0x92)
            else:
                m(0xc9,val)
            require(0xf0,"header"+str(i))
            if i==0:
                m(0xad,0x1002)
                c.emit(0xc5,0x90)
                require(0xf0,"sequence")
                c.emit(0x18,0x69,2,0,0x85,0x92)
        m(0xa9,0x0200)
        m(0x8d,0x6010)
        for i in (2,4,6,8):
            m(0xad,0x1000+i)
            m(0x8d,0x6010+i)
        m(0xa9,0x9a65)
        m(0x8d,0x601a)
        c.emit(0xe6,0x90,0xe2,0x20)
        m(0xad,0x6001)
        require(0xf0,"still_live")
        c.store(0x601c,0xa5)
        if self.prime:
            # Channel zero handles the journal. Channel four is idle until
            # the side DMA. Only set up its shared source and initial mode.
            c.emit(0xc2,0x20)
            for index,val in ((0,0x1801),(2,0xa000)):
                m(0xa9,val)
                m(0x8d,0x4340+index)
            c.emit(0xe2,0x20)
            c.store(0x4344,0x42)

    @staticmethod
    def queue(wd,lead):
        first=rows(CPU/f"s1-p{lead}-c1/events")[0][2]
        shutil.copy(TB/"service1218.lua",wd/"queue.lua")
        timeline=times()
        with (wd/"queue.bin").open("wb") as f:
            f.write(struct.pack("<I",first))
            for g,s in enumerate((ROOT/"output.txt").read_text().splitlines(),907):
                p=bytes.fromhex(s)
                f.write(struct.pack("<I",first+timeline[g])+p[1:38]+p[47:59])
            assert g==975


if __name__=="__main__":
    pace.ELF=ELF
    assert pace.schedule(ROOT)==(4370,138)
    assert set(packets(ROOT/"output.txt"))=={(399,17,98,449)}
    args=Namespace(out=Path(sys.argv[1]),mesen=Path(sys.argv[2]),rows=BASE/"cap01",
                   capture=BASE/"timed01",rtl=P/"nes-window1215/rtl01",
                   fast_blank=True,echo_registers=True,strides=[1],leads=[6,24],
                   modes=[1],continuous=True,delay_ms=0,defer=False)
    stream=Queue(args)
    stream.prime='--prime' in sys.argv[3:]
    stream.fast_side=stream.paired_side=True
    run(args,stream)
    traces(args.out,stream.log)
