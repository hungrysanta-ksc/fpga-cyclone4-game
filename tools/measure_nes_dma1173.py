# SPDX-License-Identifier: MIT
"""Execute 1173 on Cortex-M4 with modeled DMA2 and timed SPI1 replies."""
import argparse
import json
from pathlib import Path
import measure_nes_early1172 as early
from measure_nes_early1172 import pair, link, FRAME, master, sha, ROOT

DMA=0x40026400
RX,TX=DMA+16,DMA+88
SPI=0x40013000
CS=0x40020018
TC=(1<<5)|(1<<27)
DRIVER=ROOT/"tools/nes_dma1173.c"


def init(a,path):
    a.early1172=early.SOURCE
    a.dma1173=True
    arm=pair.init(a,path)
    arm.uc.mem_map(0x40010000,0x20000)
    arm.uc.mem_map(0xe000e000,0x2000)
    return arm


def replies(a,g):
    path=a.pair/("956" if g==956 else "957/6")/"responses.txt"
    return [bytes.fromhex(l.split()[2]) for l in path.read_text().splitlines()]


class Engine:
    def __init__(self,arm):
        self.arm=arm
        self.uc=arm.uc
        self.log=[]
        self.samples={}

    def get(self,a):
        return int.from_bytes(self.uc.mem_read(a,4),"little")

    def put(self,a,v):
        self.uc.mem_write(a,v.to_bytes(4,"little"))

    def call(self,name,*args,ok=1):
        first=self.arm.instructions
        result=self.arm.call(name+"1173",list(args))
        if ok is not None:assert result==ok,(name,args,result)
        self.log.append([name,self.arm.instructions-first])
        if self.get(DMA+8):
            self.put(DMA,self.get(DMA)&~self.get(DMA+8))
            self.put(DMA+8,0)
        return result

    def check(self,i,gen,n):
        assert self.get(SPI+4)&3==3 and self.get(CS)==1<<20
        for stream,direction in ((RX,0),(TX,1)):
            cr=self.get(stream)
            assert cr&1 and cr>>25==3 and (cr>>6)&3==direction and cr&1024
            assert not cr&0x7800 and self.get(stream+8)==SPI+12
            assert self.get(stream+4)==n
        assert self.get(RX)&16 and self.get(TX)&4
        b=bytes(self.uc.mem_read(self.get(TX+12),n))
        assert b==bytes([i])+gen.to_bytes(2,"big")+bytes(n-3)
        return self.get(RX+12)

    def complete(self,b):
        self.uc.mem_write(self.get(RX+12),b)
        for s in (RX,TX):
            self.put(s+4,0)
            self.put(s,self.get(s)&~1)
        self.put(DMA,TC)


class Queue(Engine):
    def __init__(self,arm,t,irq,f,packets,work,stall):
        super().__init__(arm)
        self.spi=t["spi"][:20]
        self.gen=f.g-955
        self.f=f
        self.packets=packets
        self.service=master(irq["entry_exit"]+3*irq["timer_ins"])
        self.tick=master(irq["entry_exit"]+3*max(irq["tick_ins"]))
        self.entry=irq["entry_exit"]
        self.now=self.spi[-1][2]+self.service
        self.stall=stall
        self.ready=[r["at"]+34 for r in work if r["rx"]]
        self.pending=None
        self.head=20
        self.buffers={}
        self.steps=[]
        self.running=False

    def invoke(self,op,*args,ok=1):
        result=self.call(op,*args,ok=ok)
        self.now+=master(3*self.log[-1][1])
        if self.pending is None and self.get(SPI+4)&3:
            i=len(self.spi)
            n=len(self.packets[i])
            addr=self.check(i,self.gen,n)
            assert self.now>=self.ready[i],(i,self.now,self.ready[i])
            assert i-self.head in (0,1)
            assert addr==self.buffers.setdefault(i%2,addr)
            assert len(set(self.buffers.values()))==len(self.buffers)
            self.pending=self.now+master(n*256)
            self.spi.append(["rx"+str(i),self.now,self.pending])
        return result

    def irq(self):
        end=self.pending
        assert end is not None
        b=self.packets[len(self.spi)-1]
        self.pending=None
        self.samples[len(self.spi)-1]=(pair.snapshot(self.arm),bytes(self.uc.mem_read(SPI,0x14000)))
        self.complete(b)
        self.now=max(self.now,end)+master(self.entry+self.stall*len(b))
        self.invoke("irq")

    def advance(self,clocks):
        # Interrupt at TC even inside the prefix/row/packing work. No
        # recursive call while a critical section is executing.
        while self.pending is not None and self.pending<=self.now+clocks:
            elapsed=max(0,self.pending-self.now)
            clocks-=elapsed
            self.irq()
        self.now+=clocks

    def send(self,name,n):
        assert self.pending is None and not self.get(SPI+4)&3
        end=self.now+master(n*256)
        self.spi.append([name,self.now,end])
        self.now=end+self.service

    def before(self,name,args,n):
        if name=="prefix1168":
            self.running=True
            self.invoke("begin",self.gen)
        elif self.running and n:
            while self.pending and len(self.spi)-1==self.head:self.irq()
            assert n==len(self.packets[self.head])
            dest=args[0]+(22*8 if self.head==24 else 0)
            expected=bytes(self.uc.mem_read(dest,n-4))
            if self.head==24:self.uc.mem_write(dest,bytes(n-4))
            ptr=self.invoke("take",self.head,dest,ok=None)
            assert ptr and bytes(self.uc.mem_read(ptr,n-4))==expected,(self.head,ptr)
            if self.head!=24:
                args[0]=ptr
                assert self.packets[self.head][3]&63==args[1]
            else:assert ptr==dest
        self.begin=self.now

    def after(self,r):
        if not self.running:return
        self.advance(master(r["ins"]*3))
        self.steps.append([r["name"],self.begin,self.now])
        if r["rx"] and r["name"]!="prefix1168":
            i=self.head
            self.head+=1
            self.invoke("release",i)
        if r["name"]=="issue1172":
            self.advance(master(self.f.ins*3))
            self.packed=self.now
            if self.pending:self.irq()
            assert len(self.spi)==26
            # Output uses the same bus. Retain the last unread input
            # until after the scroll transfer, with both streams idle.
            self.now+=master(128)
            self.send("OAM",136)
            self.send("scroll",41)
            self.side=self.now

    def finish(self,jobs,delay):
        assert self.head==26 and len(self.buffers)==2
        self.invoke("stop")
        self.now+=master(177*2+128)+self.service
        self.send("changes",len(jobs[1])+4)
        self.send("E9",len(jobs[2])+4)
        staged=self.now+2*self.tick
        self.now=max(0,staged)
        self.send("approve",4)
        offset=(self.gen-1)*FRAME
        assert all(x[2]<=y[1] for x,y in zip(self.spi,self.spi[1:]))
        return dict(start=self.now+offset,side=self.side+offset,staged=staged,packed=self.packed,
                    spi=self.spi,tasks=self.steps,dma=self.log,depth=2,ack_delay=delay,
                    buffer_bytes=214,arbitration=self.stall,extra_check=self.f.ins)


def measure(a,arm,f,cap,previous,irq,delay,stall=2):
    held=pair.snapshot(arm)
    reference=early.generate(a,arm,f,cap)
    pair.restore(arm,held)
    timeline=pair.timeline(reference,previous,irq,delay)
    q=Queue(arm,timeline,irq,f,replies(a,f.g),reference[0],stall)
    arm.dma1173=q
    try:
        actual=early.generate(a,arm,f,cap)
    finally:
        arm.dma1173=None
    assert actual==reference
    arm.samples=q.samples
    return actual,q.finish(actual,delay)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin","mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--arm-only",action="store_true")
    a=p.parse_args()
    a.out=a.out.resolve()
    ref,frames=link.inputs(a)
    arm=init(a,a.out/"arm")
    prior=arm.prior
    cases={};jobs_list=[]
    for f,cap in zip(frames,(a.capture,a.second)):
        jobs,t=measure(a,arm,f,cap,prior,ref["irq"],0)
        print("DMA",f.g,t,flush=True)
        jobs_list.append(t)
        prior=pair.reply(arm,f.g)
    if a.arm_only:quit()
    for lead in (6,24):
        ts=jobs_list
        key=str(lead)
        cpu=link.run_cpu(a,frames,lead,ts,True,a.out/key)
        cases[key]=dict(cpu=cpu,timing=ts,lead=lead,guards={})
        for fault in ("side","data","reference","stop"):
            bad=link.run_cpu(a,frames,lead,ts,True,a.out/(key+"-"+fault),fault)
            assert bad[0]==cpu[0] and bad[1]["show"]==-1
            assert bad[1]["opened"]==int(fault=="stop")
            cases[key]["guards"]["stop_upload" if fault=="stop" else fault]=bad[1]["opened"]
    link.rtl(a,frames,cases,origin=-80000)
