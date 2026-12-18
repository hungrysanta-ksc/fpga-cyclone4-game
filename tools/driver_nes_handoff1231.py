# SPDX-License-Identifier: MIT
"""Measure the linked RUN SPI driver on a quiescent STM32 register model."""
import struct
from run_nes_input_arm1192 import Receiver
from unicorn import UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ
import verify_nes_service1217 as v

class Driver(Receiver):
 def __init__(self,elf):
    super().__init__(elf)
    uc=self.uc
    uc.mem_map(0x40000000,0x30000)
    uc.mem_map(0x42000000,0x1000000)
    for addr,value in ((0x40020400,0x440),(0x40020420,0x555000),(0x40023830,1<<22),
       (0x42400200,1),(0x4240023c,1),(0x42408220,1),(0x40013008,2)):
        v.write(self,addr,value)
    io=0x20018800
    uc.mem_write(io,struct.pack("<6I",0,self.symbols["load_select"],0,0,0,self.symbols["wait_us"]))
    v.write(self,self.symbols["native_io165"],io)
    # GCC may qualify the private phase flag when linking with LTO.
    if "phase094" not in self.symbols:
        phase, = [v for k,v in self.symbols.items() if k.startswith("phase094.lto_priv.")]
        self.symbols["phase094"]=phase
    for name,num in (("gpio_owned",1),("phase094",4)):
        uc.mem_write(self.symbols[name],bytes([num]))
    # Literal-pool load in this link. Confirm both flag and owner below.
    uc.mem_write(v.word(self,(self.symbols["nes_diag_active"]&~1)+8),b"\1")
    self.stamps=[]
    uc.hook_add(UC_HOOK_MEM_WRITE,self.write,begin=0x40000000,end=0x4002ffff)
    uc.hook_add(UC_HOOK_MEM_READ,self.timer,begin=0x42000200,end=0x42000203)
 def timer(self,uc,kind,addr,size,value,user):
    if self.insns*3>=self.expire:v.write(self,addr,1)
 def write(self,uc,kind,addr,size,value,user):
    if addr==0x40000000 and value==21:
        assert v.word(self,0x40000024)==168
        self.expire=self.insns*3+v.word(self,0x40000024)
    if addr==0x40020018:
        self.stamps.append((value,self.insns*3))
    if addr==0x40013004 and value==3:
        self.stamps.append((3,self.insns*3))
        assert v.word(self,0x40026414)==v.word(self,0x4002645c)==self.n
        assert v.word(self,0x40026464)==0x2001a000 and v.word(self,0x4002641c)==0x2001b000
        # Payload time is handled on the shared pins. Present completion at
        # the first poll, retaining the firmware checks and teardown.
        v.write(self,0x40026400,0x08000020)
        for a in (0x40026414,0x4002645c):v.write(self,a,0)

def profile(elf):
    costs={}
    for op,n in ((225,40),(224,20),(208,8)):
        c=Driver(elf)
        c.n=n
        assert c.call("nes_cf86_check094",[])
        c.uc.mem_write(0x2001a000,bytes([op])+bytes(n-1))
        assert c.call("native_transfer165",[0,0x2001a000,0x2001b000,n])
        assert [k for k,t in c.stamps]==[16,1<<20,3,16]
        _,cs,dma,end=[t for k,t in c.stamps]
        assert v.word(c,0x40020400)==0x440 and not v.word(c,0x40013004)
        costs[op]=(cs,dma-cs,end-dma,3*c.insns-end)
    return costs
