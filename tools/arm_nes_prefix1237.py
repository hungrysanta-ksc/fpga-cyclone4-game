# SPDX-License-Identifier: MIT
"""Use one acquisition anchor per frame. Everything after it is M4 dispatch."""
import tempfile
from pathlib import Path
from arm_nes_stream1236 import ROOT as PRIOR, ELF as CONTROL, o, v, chain, base, old, r, scenario, monitor

ROOT=PRIOR.parent/"nes-window1237"
ELF=ROOT/"link02/candidate/image.elf"


def bind(image=ELF):
    o.ROOT=ROOT
    o.ELF=image
    o.bind()
    r.Run.timer_limit=50400 if image==ELF else 44800


def irq():
    timer,ticks=v.irq_profile()
    return 3*timer+24,3*max(ticks)+24


def source(mode,p):
    return PRIOR/"loop"/("chain03" if mode=="retry" else "chain04")


def load(folder,p):
    with tempfile.TemporaryDirectory() as d:
        z=chain.split(folder,Path(d),p)
    joined,retire=r.together(folder,p,z[-1])
    return old.produce(z[1])[0],joined,retire,base.measurements(folder,p),monitor(folder,p,joined)


class Prefix(r.Run):
    def begin(self,g,bus,delay,point):
        self.index=len(self.transactions)
        super().begin(g,bus,delay,point)

    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40020018 and value==1<<20:
            n=len(self.transactions)-self.index
            now=self.now()+(self.tick if self.point=="cs" else 0)
            t=(now*11904+46559)//46560
            assert 0<=o.cycles(t)-now<4
            a,b,tx,rx=self.bus[0]
            if n==0:
                t=a
            if self.predict:
                if tx[0]==208 and n>=8 and not self.passed:
                    if t+303<self.offer:
                        self.bus.appendleft((t,t+1288,*self.blank))
                    else:
                        assert rx[2]&1
                        self.passed=True
                    a,b,tx,rx=self.bus[0]
                self.bus[0]=(t,t+b-a,tx,rx)
            else:
                assert t==a,(self.g,n,tx[0],t,a)
            self.pins.append((tx[0],t-self.origin))
        super().write(uc,kind,addr,size,value,user)

    def issue(self,g,bus,mode,origin,ready=None,point=None):
        self.origin=origin
        self.pins=[]
        self.predict=ready is not None
        if self.predict:
            self.blank=bus[8][2:]
            assert not self.blank[1][2]&1 and bus[11][3][2]&1
            self.passed=False
            self.offer=ready[1][2]
            bus=bus[:8]+bus[11:]
        delay,irq_point=scenario(mode)
        assert self.frame(g,bus,delay,point or irq_point)
        assert self.sent==1 and self.retry==int(mode=="retry")
        assert self.pins[-2][0]==210 and self.pins[-1][0]==208
        return self.pins


def predict(mode,p,image=ELF,point=None):
    bind(image)
    video,buses,_,bench,states=load(source(mode,p),p)
    c=Prefix(video,*irq())
    return {g:c.issue(g,bus,mode,bench[g][1],states[g],point) for g,bus in buses.items()}
