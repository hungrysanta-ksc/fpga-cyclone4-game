# SPDX-License-Identifier: MIT
"""Check the busy D0 branch of the linked image against the SPI pin replay."""
from collections import Counter
from pathlib import Path
import re
import sys
from run_nes_input_arm1192 import REGS,crc
from test_nes_input1195 import Receiver,CANDIDATE,reset,read_blocks,WIRE

# Scaled ps, same quantization as the SPI testbench.
def wire(n):
    return (42955*2+429546+16*41236*n)/10000


def infer(folder,log):
    # Between non-status transactions there is at most one poll loop.
    # The unlogged number of empty replies is unique (681 clocks apart,
    # versus <2 clocks of timestamp and timescale rounding error).
    rows=iter((folder/"receiver.txt").read_text().splitlines())
    events=[tuple(map(int,r)) for r in re.findall(r"ARM1214 (\d+) (\d+) (\d+) (\d+) (\d+)",log)]
    charges=[]
    empty=Counter()
    prev=4  # four source clocks of common reset
    for g,j,op,start,end in events:
        instructions=0
        idle=0
        fixed=0
        while True:
            f,k,cmd,n,_,gap,repeat=map(int,next(rows).split())
            instructions+=gap
            if cmd!=208:
                break
            fixed+=wire(n)
            if repeat:
                assert not idle
                idle=repeat
        assert (g,j,op)==(f,k,cmd)
        assert abs(end-start-wire(n))<1.1
        if cmd==209:
            next(rows)
        excess=start-prev-fixed-instructions*.767045
        retries=round(excess/(wire(8)+idle*.767045)) if idle else 0
        assert retries>=0 and abs(excess-retries*(wire(8)+idle*.767045))<2,(g,j,op,excess)
        if retries:
            assert cmd==209
            empty[g,j]=retries
        charges.append((g,cmd,n,instructions+idle*retries))
        prev=end
    return events,empty,charges


class Busy(Receiver):
    max_calls=1024

    def transfer(self,uc,addr,size,userdata):
        self.op=uc.mem_read(uc.reg_read(REGS[1]),1)[0]
        if self.op!=208:
            self.actual.append((self.gen,self.op,uc.reg_read(REGS[3]),self.insns-self.last))
            self.last=self.insns
        super().transfer(uc,addr,size,userdata)

    def status(self):
        if (self.op==208 and self.index<len(self.blocks)
            and (self.index+1<len(self.blocks) or self.prepared)
            and self.empty[self.gen,self.index]):
            self.empty[self.gen,self.index]-=1
            body=bytes([0xd6,2])+self.token.to_bytes(2,'big')+bytes(2)
            return b'\0'+body+bytes([crc(body,8)])
        return super().status()

    def call(self,name,args):
        val=super().call(name,args)
        self.last-=self.insns
        return val

    def poll(self):
        at=self.index
        for _ in range(self.max_calls):
            if not super().poll():
                return 0
            if self.index!=at:
                return 1
        raise AssertionError("stalled poll")


def validate(folder,log,receiver=Busy):
    events,empty,charged=infer(folder,log)
    frames=read_blocks(WIRE)
    cpu=receiver(CANDIDATE)
    cpu.actual=[]
    cpu.last=0
    cpu.empty=empty.copy()
    reset(cpu)
    cpu.last=0
    completed=[g for g in frames if any((a,b,c)==(g,len(frames[g])-1,210) for a,b,c,*_ in events)]
    for g in completed:
        cpu.measure(g,frames[g])
    delta=Counter()
    for (g,cmd,n,ins),(a,b,c,actual) in zip(charged,cpu.actual,strict=False):
        assert (g,cmd,n)==(a,b,c)
        delta[ins-actual]+=1
    if "PASS1214 ARM" in log:
        assert not any(cpu.empty.values()) and len(charged)==len(cpu.actual)
        assert len(completed)==71
        assert min(delta)>=0
        assert sum(empty.values())==int(re.search(r"PASS1214 ARM \d+ \d+ (\d+)",log)[1])
    return dict(complete=len(completed),polls=sum(empty.values()),max_empty=max(empty.values()),
                total_instructions_to_last_D2=sum(row[3] for row in cpu.actual),
                charged_minus_linked_instructions=dict(delta))


if __name__=="__main__":
    folder=Path(sys.argv[1])
    print(validate(folder,(folder/sys.argv[2]/"capture.log").read_text()))
