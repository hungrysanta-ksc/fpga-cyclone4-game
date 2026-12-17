# SPDX-License-Identifier: MIT
"""Continuous foreground. Reserve through E0, then timestamp actual driver writes."""
from pathlib import Path
import tempfile

from flight_nes_restore1235 import ROOT as CONTROL, ELF, base, chain, old, monitor, o, r, v

ROOT=CONTROL.parent/"nes-window1236"


def bind():
    o.ROOT=ROOT
    o.ELF=ELF
    o.bind()


def scenario(mode):
    return (1800,"cs") if mode=="retry" else (768,"none")


class Stream(o.Run):
    """First pass predicts extra D0s only. Second pass uses every measured reply."""
    def begin(self,g,bus,delay,point):
        self.index=len(self.transactions)
        self.pins=[]
        super().begin(g,bus,delay,point)

    def write(self,uc,kind,addr,size,value,user):
        if (addr==0x40020018 and value==1<<20 and
                len(self.transactions)-self.index>=8):
            now=self.now()+(self.tick if self.point=="cs" else 0)
            t=(now*11904+46559)//46560
            assert 0<=o.cycles(t)-now<4
            a,b,tx,rx=self.bus[0]
            if self.predict:
                if tx[0]==208 and not self.passed:
                    if t+303<self.offer:
                        self.bus.appendleft((t,t+1288,*self.blank))
                    else:
                        assert rx[2]&1
                        self.passed=True
                a,b,tx,rx=self.bus[0]
                self.bus[0]=(t,t+b-a,tx,rx)
            else:
                # CS must really start at the first reachable tick.
                assert t==a,(self.g,tx[0],len(self.pins),t,a)
            self.pins.append((tx[0],t-self.origin))
        super().write(uc,kind,addr,size,value,user)

    def execute(self,buses,bench,mode,offers=None,point=None):
        delay,irq=scenario(mode)
        self.predict=offers is not None
        journal={}
        for g,bus in buses.items():
            self.origin=bench[g][1]
            assert bus[7][2][0]==224
            if self.predict:
                self.blank=bus[8][2:]
                assert self.blank[0][0]==208 and not self.blank[1][2]&1
                self.passed=False
                self.offer=offers[g][1][2]
                bus=bus[:8]+bus[10:]
            assert self.frame(g,bus,delay,point or irq)
            assert self.sent==1 and self.retry==int(mode=="retry")
            assert self.pins[-2][0]==210 and self.pins[-1][0]==208
            journal[g]=self.pins
        return journal


def issue(mode,p):
    bind()
    s=CONTROL/("chain03" if mode=="retry" else "chain04")
    with tempfile.TemporaryDirectory() as d:
        data=chain.split(s,Path(d),p)
    timer,ticks=v.irq_profile()
    buses,_=r.together(s,p,data[-1])
    video,_=old.produce(data[1])
    c=Stream(video,3*timer+24,3*max(ticks)+24)
    return c.execute(buses,base.measurements(s,p),mode,monitor(s,p,buses))
