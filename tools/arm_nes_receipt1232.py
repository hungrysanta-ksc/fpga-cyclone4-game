# SPDX-License-Identifier: MIT
"""Replay the linked DMA driver and caller on every recorded transaction."""
import struct
from collections import defaultdict
from driver_nes_handoff1231 import Driver,v
from report_nes_handoff1231 import RECEIVER,VIDEO,RESIDENT,SPI,cycles,base,chain
from replay_nes_receipt1232 import ROOT
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_READ

ELF=ROOT/"link02/candidate/image.elf"


class Run(Driver):
    timer_limit=22400

    def __init__(self,video,timer,tick):
        super().__init__(ELF)
        self.video=video
        self.timer_cost=timer
        self.tick=tick
        self.ctx=self.symbols["native_runtime165"]
        self.guard=SPI-16
        self.uc.mem_write(self.guard,b"\x01\x20\x70\x47")
        self.uc.mem_write(self.guard-8,b"\0\x20\x70\x47")
        self.uc.mem_write(self.ctx,bytes(1416))
        self.uc.mem_write(self.ctx+28,struct.pack("<IIIIIHH",self.sym("wait634"),
                          self.sym("transfer"),self.sym("guard"),self.ctx,4,63,63))
        self.uc.mem_write(self.ctx+63,b"\1")
        for off,value in ((0,RECEIVER),(4,VIDEO),(12,self.sym("native_transfer165")),
                          (16,self.guard|1),(20,self.guard|1),(1372,RESIDENT),(1384,6000)):
            v.write(self,self.ctx+off,value)
        v.write(self,v.TIM2+12,1)
        pc=self.symbols["first1217"]&~1
        end=min(a&~1 for a in self.symbols.values() if (a&~1)>pc)
        pc+=bytes(self.uc.mem_read(pc,end-pc)).index(b"\x30\xbf\x62\xb6")
        self.uc.hook_add(UC_HOOK_CODE,self.foreground,begin=pc,end=pc)
        self.uc.hook_add(UC_HOOK_MEM_READ,self.dwt,begin=v.DWT,end=v.DWT+3)
        self.waits=[]
        self.time=0
        self.active=False
        self.wire=False
        self.slack=defaultdict(list)
        self.transactions=[]
        self.receipts=[]
        assert self.invoke("nes_cf86_check094")
        self.invoke("nes_native165_reset",RECEIVER)

    def sym(self,name):
        return self.symbols[name]|1

    def now(self):
        return self.time+self.insns*3

    def invoke(self,name,*args):
        ok=self.call(name,list(args))
        self.time=self.now()
        assert not self.active and not self.wire
        assert not v.word(self,v.TIM2) and not v.word(self,0x40013004)
        assert v.word(self,0x40020400)==0x440
        return ok

    def dwt(self,uc,kind,addr,size,value,user):
        v.write(self,addr,self.now())
        if self.bus and self.bus[0][2][0]==225 and v.word(self,self.job):
            self.admission.append(self.now()-v.word(self,RECEIVER+8978))

    def foreground(self,uc,addr,size,user):
        # The base SPI hook already owns the bound timer method.
        # Service.wake uses a boolean of the same name during WFI.
        by_timer=not self.early
        self.timer=by_timer
        try:
            v.Service.wake(self,uc,addr,size,user)
        finally:
            del self.timer
        n=self.waits[-1]
        self.time+=n+1+self.timer_cost if by_timer else n//2+self.tick
        if self.point=="wake":self.time+=self.tick
        self.early=self.point=="early" and by_timer

    def timer(self,uc,kind,addr,size,value,user):
        if self.now()>=self.expire:v.write(self,addr,1)

    def write(self,uc,kind,addr,size,value,user):
        if addr==v.TIM2 and value==21:
            assert v.word(self,addr+36)==168
            self.expire=self.now()+168
        if addr==0x40026408:
            v.write(self,0x40026400,0)
        if addr==0x40020018 and value==1<<20:
            assert not self.active and self.bus
            self.active=True
            a,u,tx,rx=self.bus[0]
            if self.point=="cs":self.time+=self.tick
            slack=cycles(a)-self.now()
            assert slack>=0,(self.g,self.point,self.delay,hex(tx[0]),a,slack,len(self.bus))
            self.slack[tx[0]].append(slack)
            # Absolute reservation. Never move the next SPI select earlier
            # than the driver can actually reach it.
            self.time+=slack
            self.low=self.now()
        if addr==0x40013004 and value==3:
            assert self.active and not self.wire
            self.wire=True
            a,u,tx,rx=self.bus[0]
            n=v.word(self,0x4002645c)
            assert n==v.word(self,0x40026414)==len(tx)==len(rx)
            src=v.word(self,0x40026464)
            dst=v.word(self,0x4002641c)
            assert bytes(uc.mem_read(src,n))==tx,(self.g,a,hex(tx[0]),n)
            self.dma=self.now()
            uc.mem_write(dst,rx)
            self.time+=(n*3072000+11903)//11904
            self.done=self.now()
            for ptr in (0x40026414,0x4002645c):v.write(self,ptr,0)
            v.write(self,0x40026400,0x08000020)
        if addr==0x40020018 and value==16 and self.active:
            assert self.wire
            self.active=self.wire=False
            a,u,tx,rx=self.bus.popleft()
            setup=self.dma-self.low
            post=self.now()-self.done
            # CS timestamps in the dump are quantized to master clocks.
            assert abs(cycles(u)-self.now())<=6,(self.g,tx[0],a,u,setup,post,cycles(u)-self.now())
            self.transactions.append((tx[0],setup,post,self.now()))
            if tx[0]==225:
                self.sent+=1
                if self.point=="stop":v.write(self,self.ctx+20,(self.guard-8)|1)


    def begin(self,g,bus,delay,point):
        self.bus=chain.deque(bus)
        self.g,self.delay,self.point=g,delay,point
        self.sent=self.retry=0
        self.admission=[]
        self.early=point=="early"
        self.uc.mem_write(VIDEO,self.video[g])
        self.uc.mem_write(self.ctx+84,struct.pack("<IH",g-905,g-905))
        self.uc.mem_write(self.ctx+98,b"\1")
        self.uc.mem_write(RESIDENT+2560,b"\xff"*288)
        self.uc.mem_write(RESIDENT+3201,b"\1\1")
        self.job=self.symbols["issue1229"]
        assert not v.word(self,self.job)
        assert self.uc.mem_read(RECEIVER+8964,1)==b"\0"
        assert v.word(self,self.ctx+48)==(g-907)*65537

    def step(self):
        return self.invoke("nes_runtime165_step",self.ctx)

    def frame(self,g,bus,delay,point):
        self.begin(g,bus,delay,point)
        k=len(self.transactions)
        if not self.step():return False
        assert [x[0] for x in self.transactions[k:]]==[208,209,210,208]
        assert self.uc.mem_read(RECEIVER+8974,1)==b"\xff"
        assert not self.uc.mem_read(RECEIVER+8982,1)[0]
        stamp=v.word(self,RECEIVER+8978)
        self.receipt_age=self.time-stamp
        assert 0<self.receipt_age<3200
        self.receipts.append((self.receipt_age,self.slack[208][-1]))
        assert self.bus[0][2][0]==225
        self.time+=delay
        for _ in range(30):
            if point=="entry":self.time+=self.tick
            if not self.step():return False
            if self.uc.mem_read(self.job+12,1)==b"\4":
                assert not self.sent and not self.retry
                assert self.bus[0][2][0]==225
                self.retry=1
                assert v.word(self,self.job)==self.symbols["scroll1231"]
                self.uc.mem_write(VIDEO+13856,b"\xcc"*21)
                if point=="cancel":v.write(self,self.ctx+20,(self.guard-8)|1)
                if point=="changed":v.write(self,self.ctx+84,10000)
                if point=="expired":self.time+=7200
            if self.uc.mem_read(RECEIVER+8964,1)==b"\2":break
        else:raise AssertionError("END not reached")
        assert self.sent==1 and not v.word(self,self.job)
        assert v.word(self,self.ctx+48)==(g-906)*65537
        assert v.word(self,self.job+4)==g-905
        assert self.bus[0][2][0]==211
        if hasattr(self,"finish_direct"):return self.finish_direct(g)
        # Stop at the native input boundary instead of running the
        # unrelated legacy full planner after COMMIT.
        fn=self.sym("transfer")
        assert self.invoke("nes_native165_prepare",RECEIVER,1,fn,self.ctx)
        while self.bus:
            assert self.invoke("nes_native165_poll",RECEIVER,fn,self.ctx)
        assert self.uc.mem_read(RECEIVER+8964,1)==b"\4"
        assert self.uc.mem_read(RECEIVER+8930,2)==struct.pack("<H",g-969)
        self.invoke("nes_native165_consumed",RECEIVER)
        return True

    def cold(self):
        r=RESIDENT
        read=self.uc.mem_read
        assert read(r+3201,3)==bytes([0,0,1])
        assert read(r+2560,288)==bytes(288) and read(r+3152,16)==b"\xff"*16
        assert not self.invoke("nes_resident211_prepare",r,0,0,0)
        self.uc.mem_write(0x2003f000,struct.pack("<8I",self.sym("native_transfer165"),
            self.guard|1,self.guard|1,0,6000,r,1,1))
        a=self.time//3+100000
        ack=b"\xf7"+bytes(17)
        self.bus=chain.deque([(a,a+2080,b"\xe0"+bytes(19),b"\0"+ack+bytes([v.crc(ack,8)]))])
        assert self.invoke("nes_runtime165_begin",self.ctx,RECEIVER,VIDEO,VIDEO+9248)
        assert not self.bus and read(r+3201,3)==bytes(3)
        assert not v.word(self,self.job) and not v.word(self,self.job+4) and not read(self.job+12,1)[0]
        assert v.word(self,self.ctx+48)==0
        self.uc.mem_write(0x2003f000,struct.pack("<II",self.guard|1,self.ctx))
        assert self.invoke("nes_resident211_begin",r,1,1,1)
