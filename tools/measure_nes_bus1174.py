# SPDX-License-Identifier: MIT
"""Cortex-M4 SPI1 foreground, RX DMA, dual-slot tail and foreground output."""
import argparse
import json
from pathlib import Path
import measure_nes_dma1173 as dma
from measure_nes_dma1173 import early, pair, link, master, FRAME, ROOT, SPI, CS, RX, TX, DMA
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ

DRIVER=ROOT/"tools/nes_bus1174.c"


class Port(dma.Engine):
    """One shift register and one TX holding register. MMIO timestamps
    include polling instructions. DMA and interrupt service are simulated."""
    def __init__(self,arm):
        super().__init__(arm)
        self.enabled=False
        self.uc.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,self.access,
                         begin=SPI+8,end=SPI+15)
        self.uc.hook_add(UC_HOOK_MEM_WRITE,self.access,begin=CS,end=CS+3)

    def access(self,uc,event,address,size,value,user):
        if not self.enabled:return
        when=(self.arm.instructions-self.base)*3
        if address==CS:
            self.edges.append((when,value))
            return
        arrived=0 if not self.tx else min(len(self.tx),(when-self.first)//256)
        if self.fault and arrived>=self.cut:arrived=self.cut
        if event!=UC_MEM_READ:
            assert address==SPI+12 and len(self.edges)==1
            if not self.tx:self.first=when
            assert len(self.tx)-arrived<2 and when<=self.first+256*len(self.tx)
            self.tx.append(value&255)
            return
        assert arrived-self.read<=1 or self.prefix
        if self.prefix and arrived>self.read:
            ptr=self.get(RX+12)
            assert self.get(SPI+4)&1 and self.get(RX)&1 and self.get(RX+8)==SPI+12
            assert self.get(RX+4)==180-self.read
            uc.mem_write(ptr+self.read,self.reply[self.read:arrived])
            self.read=arrived
            self.put(RX+4,180-arrived)
            if arrived==180:
                self.put(RX,self.get(RX)&~1)
                self.put(DMA,32)
        if address==SPI+8:
            status=(2 if len(self.tx)-arrived<2 else 0)|(128 if len(self.tx)>arrived else 0)
            if arrived>self.read:status|=1
            if self.fault=="timeout" and arrived>=self.cut:status=0
            if self.fault=="overrun" and arrived>=self.cut:status|=64
            self.put(address,status)
        elif self.tx:
            assert arrived>self.read
            self.put(address,self.reply[self.read])
            self.read+=1

    def exchange(self,fn,args,expected,reply=None,fault=None):
        self.tx=bytearray()
        self.edges=[]
        self.read=0
        self.reply=reply if reply is not None else bytes(len(expected))
        self.fault,self.cut=fault if isinstance(fault,tuple) else (fault,8)
        self.prefix=fn=="front" and args[0]==19
        self.enabled=True
        self.base=self.arm.instructions
        try:
            rc=self.arm.call(fn+"1174",args)
        except Exception:
            from unicorn.arm_const import UC_ARM_REG_PC
            print("fault",hex(self.uc.reg_read(UC_ARM_REG_PC)),fn,args,self.edges,len(self.tx),self.read,flush=True)
            raise
        finally:self.enabled=False
        total=3*(self.arm.instructions-self.base)
        if self.get(DMA+8):
            self.put(DMA,self.get(DMA)&~self.get(DMA+8))
            self.put(DMA+8,0)
        if fault:
            assert rc==0 and self.get(CS)==16 and not self.get(SPI+4)&3
            return
        assert rc and self.tx==expected and self.read==len(expected),(fn,rc,len(self.tx),len(expected),self.tx[:20],expected[:20])
        last=self.first+256*len(expected)
        assert [v for t,v in self.edges]==[1<<20,16] and self.edges[-1][0]>=last
        return rc,self.first,total-last


def init(a,path):
    a.bus1174=True
    arm=dma.init(a,path)
    arm.port=Port(arm)
    a.headers={}
    for _,_,encoded,_ in map(json.loads,a.legacy_packets.read_text().splitlines()):
        data=bytes.fromhex(encoded)
        g=int.from_bytes(data[8:10],"little")
        if g in (956,957) and data[:2] in (b"\x09\x04",b"\x02\x05") and data[10:12]==bytes(2):
            a.headers[g,data[1]]=data
    return arm


class Bus(dma.Queue):
    def __init__(self,arm,irq,f,packets,work,stall,previous,delay,headers):
        super().__init__(arm,{"spi":[[0,0,0]]},irq,f,packets,work,stall)
        self.spi=[]
        self.overhead=[]
        self.headers=headers
        self.now=work[0]["at"]+delay+master(3*previous)
        first=bytearray(packets[0])
        for j in range(3):first[5+2*j]|=((f.scroll[0][0]>>j)&1)<<7
        packets[0]=bytes(first)
        self.invoke("start",self.gen)
        self.last=None
        arm.front_states={}

    def watermark(self):
        count=sum(x<=self.now for x in self.ready)
        self.uc.mem_write(self.arm.symbols["available1174"],bytes([count]))

    def call(self,name,*args,ok=1):
        self.watermark()
        if name in ("start","acquire","detach"):
            before=self.arm.instructions
            rc=self.arm.call(name+"1174",list(args))
            assert rc
            self.log.append([name,self.arm.instructions-before])
            return rc
        return super().call(name,*args,ok=ok)

    def move(self,label,fn,args,expected,reply=None):
        assert self.pending is None
        if label in ("rx0","rx19","OAM","changes","approve"):
            self.arm.front_states[label]=(pair.snapshot(self.arm),bytes(self.uc.mem_read(SPI,0x14000)),fn,args,expected,reply)
        rc,pre,post=self.arm.port.exchange(fn,args,expected,reply)
        start=self.now+master(pre)
        end=start+master(len(expected)*256)
        self.spi.append([label,start,end])
        self.overhead.append([label,pre,post])
        self.now=end+master(post)+self.service
        return rc

    def before(self,name,args,n):
        if len(self.spi)<20 and n:
            i=len(self.spi)
            self.now=max(self.now,self.ready[i])
            self.watermark()
            dest=args[0]
            expected=bytes(self.uc.mem_read(dest,n-4))
            self.uc.mem_write(dest,bytes(n-4))
            direct=i==19 and "stream1175" in self.arm.symbols
            ptr=self.move("rx"+str(i),"front",[i,1,dest-4 if direct else dest],
                          bytes([i,0,self.gen])+bytes(n-3),self.packets[i])
            assert bytes(self.uc.mem_read(ptr,n-4))==expected
            if i<19:
                assert self.packets[i][3]&63==args[1]
                args[0]=ptr
            else:
                assert ptr==dest and name=="prefix1168"
                if direct:assert self.get(RX+12)==dest-4
                self.config=self.registers()
                self.running=True
                self.invoke("acquire")
        elif n and self.last is not None:
            assert name=="row1167" and self.head==26
            assert self.uc.mem_read(self.last,n-4)==self.uc.mem_read(args[0],n-4)
            assert self.packets[25][3]&63==args[1]
            args[0]=self.last
        elif self.running:
            if name=="issue1172":
                fine=self.uc.mem_read(self.arm.symbols["fine1174"],1)[0]
                assert args[2]&7==fine
                args[2]=(args[2]&~7)|fine
            return super().before(name,args,n)
        self.begin=self.now

    def registers(self):
        return [self.get(r+k) for r in (RX,TX) for k in (0,4,8,12,20)]

    def send_packet(self,name,op,payload):
        seq=int.from_bytes(payload[2:4],"little") if op<2 else 0
        header=bytes([0xe9 if op==3 else 0xe1,0,self.gen,op])
        self.move(name,"send",[op,self.f.g,seq,len(payload)],header+payload)

    def after(self,r):
        if not self.running or self.last is not None:
            self.now+=master(3*r["ins"])
            if self.last is not None:self.steps.append([r["name"],self.begin,self.now])
        elif r["name"]!="issue1172":
            super().after(r)
        else:
            self.advance(master(3*r["ins"]))
            self.steps.append([r["name"],self.begin,self.now])
            self.advance(master(3*self.f.ins))
            self.packed=self.now
            if self.pending:self.irq()
            assert len(self.spi)==26 and self.head==25
            self.last=self.invoke("detach")
            self.head+=1
            assert self.config==self.registers() and not self.get(SPI+4)&3
            self.send_packet("OAM",0,self.headers[self.f.g,4])
            self.send_packet("scroll",1,self.headers[self.f.g,5])
            self.side=self.now

    def finish(self,jobs,delay):
        assert self.head==26 and len(self.buffers)==2
        self.send_packet("changes",2,jobs[1])
        self.send_packet("E9",3,jobs[2])
        staged=self.now+2*self.tick
        self.now=max(0,staged)
        self.send_packet("approve",4,b"")
        offset=(self.gen-1)*FRAME
        assert all(x[2]<=y[1] for x,y in zip(self.spi,self.spi[1:]))
        return dict(start=self.now+offset,side=self.side+offset,staged=staged,packed=self.packed,
                    spi=self.spi,tasks=self.steps,dma=self.log,depth=2,ack_delay=delay,
                    overhead=self.overhead,arbitration=self.stall,extra_check=self.f.ins)


def measure(a,arm,f,cap,previous,irq,delay,stall=2,latency=0):
    held=pair.snapshot(arm)
    reference=early.generate(a,arm,f,cap)
    pair.restore(arm,held)
    q=Bus(arm,irq,f,dma.replies(a,f.g),reference[0],stall,previous,delay,a.headers)
    q.entry+=latency
    arm.dma1173=q
    try:
        actual=early.generate(a,arm,f,cap)
    finally:
        arm.dma1173=None
    assert actual==reference
    arm.samples=q.samples
    return actual,q.finish(actual,delay)



def ack_bus(arm,r,irq,g):
    # Derive E0 with the timed SPI register loop. The FPGA status and
    # E8 rearm response still have the diagnostic 1170 layout.
    import struct
    token,count=(1700,12) if g==956 else (1704,13)
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    transfers=[]
    cursor=r["prefix"]
    addr=pair.SCRATCH

    def transfer(cmd,tx,rx):
        nonlocal cursor
        arm.uc.mem_write(addr+32,tx)
        arm.uc.mem_write(addr,bytes(len(rx)))
        _,pre,post=arm.port.exchange("control",[addr+32,addr,len(tx)],tx,rx)
        assert arm.uc.mem_read(addr,len(rx))==rx
        begin=cursor+master(pre)
        end=begin+master(256*len(tx))
        transfers.append([cmd,begin,end])
        cursor=end+master(post)+service
        return begin

    # Measure setup with a dry run on a snapshot. This is the timestamp
    # of the first clocked byte, not the Python issue time.
    held=pair.snapshot(arm)
    transfer("probe",b"\xe0"+bytes(19),bytes(20))
    pair.restore(arm,held)
    setup=transfers.pop()[1]-r["prefix"]
    cursor=r["prefix"]
    while True:
        start=cursor+setup
        done=start>=r["ack_clocks"]
        rx=bytearray(20)
        rx[1]=0xf7
        if done:
            rx[2]=2
            rx[7:19]=struct.pack("<BBHIHBB",1,3,token,37,g,0x65,0x9a)
            arm.uc.mem_write(addr,bytes(rx[:19])+bytes([pair.crc(rx[1:19])^1]))
            assert arm.call("poll1170",[addr,token])==0
        rx[19]=pair.crc(rx[1:19])
        assert transfer("E0",b"\xe0"+bytes(19),bytes(rx))==start
        first=arm.instructions
        assert arm.call("poll1170",[addr,token])==(1 if done else 2)
        cursor+=master(3*(arm.instructions-first))
        if done:break
    valid=cursor
    rx=bytearray(20)
    rx[1:3]=bytes([0xd7,4])
    rx[19]=pair.crc(rx[1:19])
    arm.uc.mem_write(addr,bytes(rx))
    first=arm.instructions
    assert arm.call("rearm1170",[addr,addr+32,g,count])==1
    tx=bytes(arm.uc.mem_read(addr+32,7))
    assert tx[5]==pair.crc(tx[:5]) and tx[6]==165
    cursor+=master(3*(arm.instructions-first))
    transfer("EA",tx,bytes(7))
    transfer("E8",b"\xe8"+bytes(19),bytes(rx))
    return dict(spi=transfers,checked=valid,rearmed=cursor)
def run(init=init,measure=measure):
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
        print("DMA",f.g,t["staged"],t["side"],t["start"],t["overhead"],flush=True)
        jobs_list.append(t)
        prior=pair.reply(arm,f.g)
    if a.arm_only:return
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


if __name__=="__main__":
    run()
