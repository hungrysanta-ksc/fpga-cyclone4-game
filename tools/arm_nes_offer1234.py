# SPDX-License-Identifier: MIT
"""Run the linked timer without CS slots after E0. Post-D1 latency is a sensitivity test."""
import arm_nes_receipt1232 as arm
import report_nes_receipt1232 as r
from report_nes_receipt1232 import v,old,chain,cycles,Run
from test_nes_offer1234 import ROOT

BASE=arm.ELF
ELF=ROOT/"link03/candidate/image.elf"


def bind():
    r.ROOT=ROOT
    arm.ELF=r.ELF=old.ELF=ELF
    Run.timer_limit=44800
    old.bind()


class Free(Run):
    """Only the post-E0 dispatch time is free. Do not predict later DMA."""
    def __init__(self,elf,video,timer,tick):
        saved=arm.ELF
        try:
            arm.ELF=elf
            super().__init__(video,timer,tick)
        finally:
            arm.ELF=saved

    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40020018 and value==1<<20 and len(self.transactions)>=8:
            # Round up to the next master tick, never wait for a D0 slot.
            now=self.now()+(self.tick if self.point=="cs" else 0)
            t=(now*11904+46559)//46560
            assert 0<=cycles(t)-now<4
            a,u,tx,rx=self.bus[0]
            if tx[0]==209 or self.tail:
                if not self.tail:
                    assert self.samples[-1]>=self.offer
                if tx[0]==208 and rx[2]&1:
                    # Shift the observed refill duration with the new
                    # D2 or D3 edge. A new SRAM arbitration trace might
                    # change this duration. This is a sensitivity only.
                    delay,latch=self.lags.pop(0)
                    assert self.tail[-1][0] in (210,211)
                    margin=t+latch-self.tail[-1][1]-delay
                    assert margin>0
                    self.margins.append(margin)
                self.bus[0]=(t,t+u-a,tx,rx)
                self.tail.append((tx[0],t+u-a,t))
                return super().write(uc,kind,addr,size,value,user)
            assert self.bus[0][2][0]==208
            sample=t-self.origin+self.latch
            self.samples.append(sample)
            if sample<self.offer:
                # Early retries in the nominal comparison see no bytes.
                # The late-offer injection holds the old valid-CRC partial
                # reply, not a fabricated success or a guessed D1 length.
                assert sample<self.counts or self.late
                negative=self.partial if sample>=self.counts else self.blank
                assert not negative[1][2]&1
                self.bus.appendleft((t,t+1288,*negative))
            else:
                assert self.bus[0][3][2]&1
                self.bus[0]=(t,t+1288,*self.bus[0][2:])
        super().write(uc,kind,addr,size,value,user)

    def measure(self,bus,partial,origin,counts,offer,latch,delay,point,lags,late=0):
        # Start at generation 970 with the previous output prepared. Everything through E0 uses the original wire events.
        assert [x[2][0] for x in bus[:12]]==[208,209,210,208,225,208,208,224,208,208,208,209]
        self.origin,self.counts,self.latch=origin,counts,latch
        self.offer,self.late=offer+late,late
        self.partial,self.blank=partial,bus[8][2:]
        self.samples=[]
        self.tail=[]
        self.margins=[]
        self.lags=list(lags)
        assert self.frame(970,bus[:8]+bus[10:],delay,point)
        assert not self.lags and len(self.margins)==3
        assert self.tail[-2][0]==210 and self.tail[-1][0]==208
        return dict(samples=self.samples,d1=self.tail[0][2]-origin,
                    ready_margin=self.samples[-1]-self.offer,
                    sensitivity=dict(margins=self.margins,last_d2=self.tail[-2][1]-origin,
                                     confirmed=self.tail[-1][1]-origin))


class Interrupted(Run):
    def foreground(self,*args):
        if v.word(self,v.TIM2+36)>22400:
            self.stopped=len(self.transactions)
            v.write(self,self.ctx+20,(self.guard-8)|1)
        super().foreground(*args)


def unpaced(video,bus,partial,origin,counts,offer,latch,timer,tick,mode,states):
    out={}
    delay=1800 if mode=="retry" else 768
    lags=[(e[2]-bus[i][1],e[4]) for e,i in zip(states[2:],(12,15,20),strict=True)]
    for point in ("none","wake","early","entry","cs"):
        def measure(link,late=0):
            c=Free(link,video,timer,tick)
            return c.measure(bus,partial,origin,counts,offer,latch,delay,point,lags,late)
        a=measure(BASE)
        b=measure(ELF)
        late=measure(ELF,1024)
        assert len(b["samples"])+1==len(a["samples"])==len(late["samples"])
        assert b["d1"]<a["d1"] and min(b["ready_margin"],late["ready_margin"])>0
        tail_gain=a["sensitivity"]["last_d2"]-b["sensitivity"]["last_d2"]
        assert tail_gain>0
        out[point]=dict(control=a,candidate=b,delayed=late,gain=a["d1"]-b["d1"],
                        sensitivity_gain=tail_gain)
    return out


def interrupt(video,bus,timer,tick,mode):
    c=Interrupted(video,timer,tick)
    assert not c.frame(970,bus,1800 if mode=="retry" else 768,"cs")
    assert c.stopped==len(c.transactions)==10
    code=c.uc.mem_read(c.ctx+1406,1)[0]
    assert code and not c.step() and len(c.transactions)==c.stopped
    c.cold()
    ref=r.FullReference(ELF)
    chain.pace.reset(ref)
    ref.trace=[]
    ref.save=True
    blocks=[bytes.fromhex(b) for g,i,b in (line.split() for line in old.D1.read_text().splitlines()) if g=='905']
    ref.measure(905,blocks)
    r.fallback(c,ref)
    return dict(code=code,transactions=c.stopped,blocks=len(blocks),map_bytes=4096)


def timer_edges(video,bus,timer,tick,mode):
    c=Run(video,timer,tick)
    delay=1800 if mode=="retry" else 768
    c.begin(970,bus,delay,"none")
    assert c.step()
    c.time+=delay
    for _ in range(16):
        assert c.step()
        if len(c.transactions)>=10:break
    assert len(c.transactions)==10
    assert v.word(c,c.job)==0 and v.word(c,c.job+4)
    # State reached by the linked runtime after E0 and the two empty
    # polls. Exercise wrap and a stale generation without changing the
    # count records or the firmware's timer/IRQ code.
    stamp=c.job+16
    last=r.RECEIVER+8978
    age=v.word(c,last)-v.word(c,stamp)
    assert 22400<226400-age<=44800
    saved=c.uc.mem_read(c.job,20)
    def check(span,expected,stale=False):
        c.uc.mem_write(c.job,bytes(saved))
        if stale:v.write(c,c.job+8,v.word(c,c.job+8)^0x10000)
        c.time=0x100000000+20000
        c.uc.mem_write(last-4,b"\xff")
        v.write(c,last,c.time)
        v.write(c,stamp,c.time-span)
        assert v.word(c,stamp)>v.word(c,last)
        i=len(c.waits)
        assert c.invoke("first1217",r.RECEIVER,1)
        assert len(c.waits)==i+1
        used=c.waits[-1]
        assert expected-200<used<=expected,(span,used,expected)
        return used
    return dict(at_limit=check(226400-44800,44800),
                beyond=check(226400-44801,22400),
                expired=check(226401,22400),
                wrap=check(age,226400-age),stale=check(age,22400,True))
