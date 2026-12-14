# SPDX-License-Identifier: MIT
"""Count the linked caller gate, IRQ bodies and window transfers in retry slots."""
from collections import Counter
from pathlib import Path
import tempfile
import math
import struct
import re
import sys
import verify_nes_wait1214 as old
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_PRIMASK
from run_nes_input_arm1192 import RECEIVER,SPI,crc
from test_nes_service1217 import ELF,ROOT,packets,pace,Output
from verify_nes_paced1216 import breakdown
from test_nes_input1195 import reset,read_blocks

DWT=0xe0001004
TIM2=0x40000000
ISER=0xe000e100


def write(m,a,v):
    m.uc.mem_write(a,struct.pack("<I",v&0xffffffff))


def word(m,a):
    return int.from_bytes(m.uc.mem_read(a,4),"little")


def irq_profile():
    cpu=pace.Receiver(ELF)
    cpu.uc.mem_map(TIM2,0x30000)
    cpu.uc.mem_map(0x42000000,0x1000000)
    cpu.call("TIM2_IRQHandler",[])
    assert word(cpu,cpu.symbols["wokefromtimer"])==1
    timer=cpu.insns
    tick=[]
    for i in range(130):
        cpu.call("SysTick_Handler",[])
        tick.append(cpu.insns)
    assert word(cpu,cpu.symbols["ticks"])==len(tick)
    return timer,tick


class Service(old.Busy):
    drain_slot=1
    def __init__(self,elf):
        super().__init__(elf)
        self.uc.mem_map(TIM2,0x1000)
        self.uc.mem_map(0x42000000,0x1000)
        write(self,TIM2+12,1)
        self.now=0xffffff00
        self.retry=False
        self.timer=True
        self.waits=[]
        self.side=Counter()
        self.gates=Counter()
        self.calls=0
        self.ctx=self.symbols["native_runtime165"]
        self.guard=SPI-16
        self.uc.mem_write(self.guard,b"\x01\x20\x70\x47")
        write(self,self.ctx,RECEIVER)
        write(self,self.ctx+1410,7)
        pc=self.symbols["first1217"]&~1
        end=min(a&~1 for a in self.symbols.values() if (a&~1)>pc)
        code=bytes(self.uc.mem_read(pc,end-pc))
        address=pc+code.index(b"\x30\xbf\x62\xb6")
        self.uc.hook_add(UC_HOOK_CODE,self.wake,begin=address,end=address)

    def wake(self,uc,addr,size,user):
        # Timer IRQ is profiled separately. Emulate the hardware countdown,
        # NVIC clear and the ISR's only shared write, or wake on unrelated IRQ.
        assert uc.reg_read(UC_ARM_REG_PRIMASK)==1
        assert word(self,ISER)==1<<28 and word(self,TIM2)==29
        cycles=word(self,TIM2+36)
        assert 0<cycles<=getattr(self,"timer_limit",11200)
        self.waits.append(cycles)
        write(self,ISER,0)
        if self.timer:
            write(self,self.symbols["wokefromtimer"],1)
        uc.reg_write(UC_ARM_REG_PC,(addr+2)|1)

    def status(self):
        r=super().status()
        if self.op==208 and self.index==0 and (r[2]&1)==0:
            self.retry=True
        return r

    def call(self,name,args):
        if name=="nes_native165_poll":
            self.calls+=1
            if self.retry:
                self.retry=False
                j=self.side[self.gen]
                self.side[self.gen]+=1
                # Resume the waiting output loop first. Once the prepared
                # output job finishes, foreground uses only the remainder.
                side=self.gen>=907 and j in (0,self.drain_slot)
                if side:
                    assert super().call("wait634",[self.ctx,self.guard|1,2,0])
                    assert not self.events and self.insns==118
                    self.gates["yield"]+=self.insns
                elapsed=(3*(399+17)+round(old.wire(40)*84/21.477272)
                         if j==0 else 3*(98+449)+round(old.wire(20)*84/21.477272)) if side else 0
                if side:
                    elapsed+=3*self.insns
                write(self,DWT,self.now+elapsed)
                assert super().call("first1217",[RECEIVER,1])
                assert not word(self,TIM2) and self.uc.reg_read(UC_ARM_REG_PRIMASK)==0
                self.gates["foreground"]+=self.insns
                self.gates["expired" if elapsed>=11200 else "sleep"]+=self.insns
                self.now+=13110
            write(self,DWT,self.now)
        result=super().call(name,args)
        if name=="nes_native165_poll":
            assert self.events, "polled receiver during hold"
        return result


def guard_cases(elf=ELF,limit=11200):
    c=Service(elf)
    c.timer_limit=limit
    c.gen=907
    c.actual=[]
    c.empty=Counter({(907,0):1})
    c.blocks=[b"",b""]
    c.last=0
    reset(c)
    assert pace.Receiver.poll(c) and c.retry
    c.timer=False
    assert not c.call("first1217",[RECEIVER,1]) and c.waits==[limit]
    assert word(c,TIM2)==0 and c.uc.reg_read(UC_ARM_REG_PRIMASK)==0
    write(c,TIM2,1)
    assert not c.call("first1217",[RECEIVER,1]) and word(c,TIM2)==1
    write(c,TIM2,0)
    write(c,DWT,c.now+(limit-1))
    assert not c.call("first1217",[RECEIVER,0])
    write(c,DWT,c.now+limit)
    assert c.call("first1217",[RECEIVER,0])
    c.empty[907,0]=1
    c.retry=False
    assert pace.Receiver.poll(c) and c.retry
    reset(c)
    assert c.call("first1217",[RECEIVER,1]) and len(c.waits)==1
    return ["unrelated IRQ","busy timer","DWT wrap","expiry","reset while deferred"]


def runtime_probe(elf=ELF,limit=11200):
    # Actual runtime offsets from the linked DWARF, not the logical wire layout.
    c=Service(elf)
    c.timer_limit=limit
    c.gen=907
    c.actual=[]
    c.last=0
    c.empty=Counter({(907,0):4})
    c.blocks=[b"",b""]
    reset(c)
    s=c.symbols["native_runtime165"]
    guard=SPI-16
    c.uc.mem_write(guard,b"\x01\x20\x70\x47")
    for off,v in [(0,RECEIVER),(12,SPI|1),(16,guard|1),(20,guard|1),
                  (24,0),(1384,6000),(1410,7)]:
        write(c,s+off,v)
    def step():
        assert c.call("nes_runtime165_step",[s])
        assert [e["op"] for e in c.events]==["D0"]
        return c.insns
    first=step()
    assert c.call("wait634",[s,guard|1,2,0]) and not c.events and not c.waits
    back=c.insns
    wake=step()
    assert c.waits==[limit]
    # STOP at the next service boundary must win over a pending timer.
    c.uc.mem_write(guard-8,b"\0\x20\x70\x47")
    write(c,s+20,(guard-8)|1)
    assert not c.call("nes_runtime165_step",[s]) and not c.events
    assert c.waits==[limit] and c.uc.mem_read(s+1406,1)==b"\2"
    return dict(initial=first,output_yield=back,wake=wake,stop_before_rearm=True)


def reject_e0(packet):
    from test_nes_service1217 import CTX,DATA
    checks=[]
    for i in (19,8,15,18):
        m=Output(ELF)
        guard=SPI-16
        m.uc.mem_write(guard,b"\x01\x20\x70\x47")
        m.uc.mem_write(CTX,struct.pack("<IIIII",0,SPI|1,guard|1,CTX,4))
        m.uc.mem_write(CTX+35,b"\1")
        m.packet=packet[1:38]
        m.uc.mem_write(DATA,m.packet)
        assert m.call("nes_window184_enqueue",[CTX,DATA,37])
        rx=bytearray(packet[40:])
        rx[i]^=1
        if i!=19:
            rx[19]=crc(rx[1:19],8)
        m.reply=bytes(rx)
        assert not m.call("nes_window184_drain",[CTX,DATA+128])
        checks.append(i)
    return checks


def validate(root,log,drain_slot=1):
    frames=read_blocks(root/"direct.hex")
    events,empty,charges=old.infer(root,log)
    c=Service(ELF)
    c.drain_slot=drain_slot
    c.last=0
    c.actual=[]
    c.empty=empty.copy()
    reset(c)
    c.last=0
    for g in frames:
        c.measure(g,frames[g])
    assert not any(c.empty.values()) and len(frames)==71
    delta=Counter()
    for x,y in zip(charges,c.actual,strict=True):
        assert x[:3]==y[:3]
        delta[x[3]-y[3]]+=1
    assert min(delta)>=0
    assert c.side=={g:empty[g,0] for g in frames}
    assert min(c.side[g] for g in range(907,976))>drain_slot
    assert len(c.waits)==sum(c.side.values())-69
    before=breakdown(pace.ROOT,(pace.ROOT/"cap01/capture.log").read_text())
    after=breakdown(root,log)
    assert before==after
    service=[tuple(map(int,a)) for a in re.findall(r"SERVICE1217 (\d+) (\d+) (\d+) (\d+)",log)]
    assert [(g,n) for g,n,t,u in service]==[(g,n) for g in range(907,976) for n in (40,20)]
    assert all(0<u-t<=3352 for g,n,t,u in service)
    for g,n,t,u in service:
        assert max(end for f,_,op,_,end in events if f==g-1 and op==210)<t
        assert u<next(start for f,_,op,start,_ in events if f==g and op==209)
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"output.txt"
        costs=packets(path)
        assert path.read_bytes()==(root/"output.txt").read_bytes()
        rejected=reject_e0(bytes.fromhex(path.read_text().splitlines()[0]))
    assert set(costs)=={(399,17,98,449)}
    sender=sum(map(sum,costs))
    timer,body=irq_profile()
    ticks=math.ceil(events[-1][-1]/214772.72)
    assert ticks<=len(body)
    n=len(c.waits)
    irq=timer*n+sum(body[:ticks])
    # Include an additional conservative foreground bound without credit
    # for cycles between saving the timestamp and the next gate.
    runtime=runtime_probe()
    runtime["wake_slack_with_systick"]=4370*3-11201-3*(runtime["wake"]+timer+max(body))-48
    assert runtime["wake_slack_with_systick"]>0
    # DWT age is sampled after a completed transfer. Reserve all caller
    # checks as well as the ISR entry and exit, including coincident SysTick.
    windows={}
    # E1 and its caller consume the entire hold, so no timer is armed.
    for size,sleep,work in [(40,0,416),(20,3842,547),(0,11200,0)]:
        cycles=3*(146+work+(118 if size else 0))
        if sleep:
            cycles+=3*(c.gates['sleep']//n+timer)+24+sleep+1
        else:
            cycles+=3*c.gates["expired"]//69
        if size:
            cycles+=round(old.wire(size)*84/21.477272)
        windows[size]=dict(cycles=cycles,slack=4370*3-cycles,
                           slack_with_systick=4370*3-cycles-3*max(body)-24)
    assert min(w["slack_with_systick"] for w in windows.values())>=0
    assert set(c.waits)=={3842,11200}
    receiver=sum(y[-1] for y in c.actual)
    return dict(complete=len(frames),polls=sum(empty.values()),max_empty=max(empty.values()),
                receiver_calls=c.calls,no_transfer_receiver_calls=0,receiver_and_gate=receiver,
                output_instructions=sender,irq_instructions=irq,
                total_instructions_to_last_D2=receiver+sender+irq,
                timer_irq=timer,timer_count=n,systick_count=ticks,systick_range=[min(body),max(body)],
                exception_cycles=(n+ticks)*24,service_budget=windows,
                countdown_cycles_histogram=dict(Counter(c.waits)),gates=dict(c.gates),
                gate_cases=guard_cases(),runtime=runtime,rejected_e0_byte=rejected,
                output_transactions=len(service),output_wire_bytes=sum(x[1] for x in service),
                output_inside_first_wait=service,empty_first=after["first"],empty_later=after["later"],
                charged_minus_linked_receiver=dict(delta))


if __name__=="__main__":
    print(irq_profile()[0],guard_cases(),runtime_probe())
