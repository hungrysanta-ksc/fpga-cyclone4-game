# SPDX-License-Identifier: MIT
"""Linked Cortex-M4 SD reader and timer. Card and cartridge pins are test devices."""
from pathlib import Path
import sys,json
from replay_nes_phase1263 import ARM
from pins_nes_card1255 import Card,REGS,lab,crc7,lanes,CMD,DAT0,DATA
from fat_nes_reuse1252 import emit,SimpleNamespace
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_READ
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_SP,
                               UC_ARM_REG_XPSR,UC_ARM_REG_PRIMASK,UC_ARM_REG_BASEPRI)

ELF=ARM/"link01/candidate/image.elf"
END=lab.RETURN
PERIOD=840000

class Run(Card):
    def __init__(self,offset,elf=ELF):
        super().__init__(0,elf)
        self.uc.mem_map(0x40020000,0x2000)
        self.uc.mem_map(0x42418000,4096)
        self.uc.mem_map(0x42400000,0x10000)
        self.uc.mem_write(0x42400200,b"\1")
        self.uc.hook_add(UC_HOOK_MEM_READ,self.pin,begin=0x40020000,end=0x42418fff)
        at=self.sym("nes_game149_transfer")&~1
        self.uc.hook_add(UC_HOOK_CODE,self.observe,begin=at,end=at)
        self.offset=self.next_tick=offset
        self.interrupts=[]
        self.active=self.pending=False
        self.wire=self.service=0
        self.unread=self.response_bits=self.wait=0
        self.samples=0
        self.observations=[]
        self.low=lab.STACK
        self.stage="boot"
        self.min_sp=lab.STACK

    def observe(self,u,pc,size,arg):
        _,tx,rx,_=(u.reg_read(r) for r in REGS)
        op=u.mem_read(tx,1)[0]
        assert op in (0x70,0x73),hex(op)
        u.mem_write(rx,bytes([0,0xe5 if op==0x70 else 0xe6,0,0,0,0,0,0 if op==0x70 else 3]))
        self.observations.append([self.i,op,self.insns])
        self.wire+=8*256
        u.reg_write(UC_ARM_REG_R0,1)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

    def device(self,u,pc,size,name):
        if name=="native_service165":
            self.service+=1
            return
        if name=="disk_status":return
        if name=="disk_read":
            assert not self.unread and not self.remaining
        super().device(u,pc,size,name)

    def command(self,u,pc,size,arg):
        ptr,_,dst=(u.reg_read(r) for r in REGS[:3])
        command=bytes(u.mem_read(ptr,6))
        sector=int.from_bytes(command[1:5],"big")
        assert command[0]==81 and crc7(command[:5])==command[5] and self.remaining==(sector,dst)
        assert not self.unread and not self.response_bits and not self.wait
        self.remaining=None
        self.disk+=512
        self.sectors.append((self.i,sector,1,lab.STACK-u.reg_read(UC_ARM_REG_SP)))
        self.responses.append([self.i,sector,self.insns])
        r=bytes([17,0,0,9,0])
        self.cmd=int.from_bytes(r+bytes([crc7(r)]),"big")
        self.response_bits=self.wait=49
        self.bits=lanes(self.image[sector*512:(sector+1)*512])
        self.unread=1040
        if len(self.sectors)%250==0:print(self.stage,len(self.sectors),self.i,len(self.interrupts),flush=True)

    def pin(self,u,access,addr,size,value,arg):
        if addr==CMD:
            self.response_bits-=1
            v=(self.cmd>>self.response_bits)&1
        elif addr==DAT0:
            self.wait-=1
            assert self.wait>=0
            v=int(self.wait>0)
        elif addr==DATA:
            assert self.unread>0
            v=self.bits[1040-self.unread]<<8
            self.unread-=1
            self.samples+=1
        else:return
        u.mem_write(addr,v.to_bytes(size,"little"))

    def transfer(self,u,pc,size,data):
        n=u.reg_read(REGS[3])
        self.wire+=256*n
        super().transfer(u,pc,size,data)

    def elapsed(self):return 3*(self.cost+self.insns)+self.wire
    def count(self,u,pc,size,data):
        if not self.active and pc!=END and self.elapsed()>=self.next_tick and not u.reg_read(UC_ARM_REG_PRIMASK):
            assert not u.reg_read(UC_ARM_REG_BASEPRI)
            self.pending=True
            u.emu_stop()
            return
        super().count(u,pc,size,data)

    def irq(self,u):
        # Stop at a block boundary. Preserve thread context, reserve aligned
        # Cortex-M basic exception frame and charge 12 clocks each way.
        self.pending=False
        self.active=True
        ctx=u.context_save()
        sp=(u.reg_read(UC_ARM_REG_SP)-32)&~7
        u.reg_write(UC_ARM_REG_SP,sp)
        u.reg_write(UC_ARM_REG_LR,END|1)
        u.reg_write(UC_ARM_REG_XPSR,(1<<24)|15)
        start=self.insns
        tick=self.sym("ticks")
        before=int.from_bytes(u.mem_read(tick,4),"little")
        lag=self.elapsed()-self.next_tick
        self.next_tick+=PERIOD
        self.insns+=8
        u.emu_start(self.sym("SysTick_Handler")|1,END+2,count=5000)
        assert u.reg_read(UC_ARM_REG_PC)==END and u.reg_read(UC_ARM_REG_SP)==sp
        assert int.from_bytes(u.mem_read(tick,4),"little")==before+1
        self.interrupts.append([self.stage,self.i,start,self.insns-start,lag,self.unread])
        u.context_restore(ctx)
        self.active=False

    def invoke(self,name,*args):
        self.stage=name
        self.events=[];self.insns=0
        u=self.uc
        for reg,val in zip(REGS,args):u.reg_write(reg,val)
        assert len(args)<=4
        u.reg_write(UC_ARM_REG_SP,lab.STACK)
        u.reg_write(UC_ARM_REG_LR,END|1)
        u.reg_write(UC_ARM_REG_XPSR,1<<24)
        pc=self.sym(name)
        while True:
            try:u.emu_start(pc|1,END+2,count=60000000)
            except Exception:
                print(name,hex(u.reg_read(UC_ARM_REG_PC)),self.i,len(self.sectors),self.unread,len(self.interrupts))
                raise
            pc=u.reg_read(UC_ARM_REG_PC)
            if not self.pending:break
            self.irq(u)
            assert self.insns<150000000
        assert pc==END,(name,hex(pc))
        self.cost+=self.insns
        return u.reg_read(UC_ARM_REG_R0)

def exercise(a,dest):
    a.base_reply=lab.response
    lab.response=a.reply
    try:result=a.exercise()
    finally:lab.response=a.base_reply
    assert not a.remaining and not a.unread and a.samples==1040*len(a.sectors)
    assert a.low>a.sym("__bss_end__") and not result["warning"]
    assert len(a.spans)==198 and a.service and any(x[-1] for x in a.interrupts)
    result.update(pin_insns=0,delay_us=0,offset=a.offset,irq=len(a.interrupts),
                  irq_in_payload=sum(bool(x[-1]) for x in a.interrupts),service=a.service,
                  samples=a.samples,margin=a.low-a.sym("__bss_end__"),menu=a.menu_steps)
    for g,i,j in ((970,0,100),(972,100,198)):
        path=dest/"fast"/str(g)
        path.mkdir(parents=True)
        trace=[[g+int(idx>i),op,n,t] for idx,op,n,t in a.inputs if i<=idx<j]
        (path.parent/f"trace{g}.json").write_text(json.dumps(trace))
        emit(path,SimpleNamespace(spi=[],writes=a.writes[i:j],acks=a.acks[i:j]))
        (path/"cycles.json").write_text(json.dumps(a.spans[i:j]))
        for f in ("receipts.bin","arrivals.tsv","expected.txt"):
            assert (path/f).read_bytes()==(ARM/f"fast/sd0/fast/{g}/{f}").read_bytes()
    for name,rows in (("observer",a.observations),("irq",a.interrupts),("reads",a.responses),("arm",result)):
        (dest/f"{name}.json").write_text(json.dumps(rows))
    print(result,flush=True)

if __name__=="__main__":
    lab.STACK=0x2000fd00
    exercise(Run(int(sys.argv[2])),Path(sys.argv[1]))
