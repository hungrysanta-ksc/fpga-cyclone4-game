# SPDX-License-Identifier: MIT
"""Drive the linked STM32 CMD17 path up to the pin transaction."""
import json,struct,sys
from pathlib import Path
from fat_nes_reuse1252 import emit,SimpleNamespace,Trace,ROOT,LINK,lab,REGS
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_SP

ELF=ROOT/LINK/"candidate/image.elf"

def crc7(data):
    x=0
    for v in data:
        x^=v
        for _ in range(8):x=((x<<1)^(0x12 if x&128 else 0))&255
    return x|1

class Card(Trace):
    def __init__(self,delay,elf=ELF):
        super().__init__(elf)
        self.delay_us=delay
        self.uc.mem_map(0x42410000,4096) # inserted card, PC13 bit-band
        self.uc.mem_write(self.sym("disk_state"),b"\2")
        self.uc.mem_write(self.sym("ccs"),b"\1")
        addr=self.sym("send_command_fast")&~1
        self.uc.hook_add(UC_HOOK_CODE,self.command,None,begin=addr,end=addr)
        self.pin_insns=0
        self.remaining=None
        self.inject=None
        self.responses=[]
    def device(self,u,pc,size,name):
        if name=="disk_read":
            drive,dst,sector,n=(u.reg_read(r) for r in REGS)
            assert not drive and n==1 and dst and sector<8192
            self.remaining=(sector,dst)
            return
        super().device(u,pc,size,name)
    def command(self,u,pc,size,data):
        ptr,rsp,dst=(u.reg_read(r) for r in REGS[:3])
        cmd=bytes(u.mem_read(ptr,6))
        sector=int.from_bytes(cmd[1:5],"big")
        assert cmd[0]==0x51 and crc7(cmd[:5])==cmd[5] and self.remaining==(sector,dst),(cmd,self.i)
        self.remaining=None
        self.disk+=512
        self.sectors.append((self.i,sector,1,lab.STACK-u.reg_read(UC_ARM_REG_SP)))
        self.responses.append([self.i,sector,self.insns])
        u.mem_write(dst,bytes(self.image[sector*512:sector*512+512]))
        u.mem_write(self.sym("ticks"),struct.pack("<I",len(self.sectors)*(28*self.delay_us+self.pin_insns)//280000))
        r=bytearray([17,0,0,9,0])
        if self.inject=="status":r[1]=128
        if self.inject=="wrong":r[0]=18
        r.append(crc7(r))
        if self.inject=="crc":r[5]^=2
        u.mem_write(rsp,bytes(r))
        u.reg_write(UC_ARM_REG_R0,0 if self.inject=="timeout" else 6)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

def run(dest,delay,elf=ELF):
    lab.STACK=0x2000fd00
    dest.mkdir()
    a=Card(delay,elf)
    pins=dest.parent/"pins.json"
    if pins.exists():a.pin_insns=json.loads(pins.read_text())["charge"]
    a.base_reply=lab.response
    lab.response=a.reply
    try:result=a.exercise()
    finally:lab.response=a.base_reply
    ref=ROOT/"fat02"
    expected=json.loads((ref/"fast-io.json").read_text())[1]
    assert [r[:3] for r in expected]==[list(r[:3]) for r in a.sectors]
    assert len(a.spans)==198 and not a.remaining and not result["warning"]
    result.update(delay_us=delay,pin_insns=a.pin_insns,reads=a.phases)
    for g,i,j in ((970,0,100),(972,100,198)):
        path=dest/"fast"/str(g)
        path.mkdir(parents=True)
        trace=[[g+int(idx>i),op,n,t] for idx,op,n,t in a.inputs if i<=idx<j]
        (path.parent/f"trace{g}.json").write_text(json.dumps(trace))
        emit(path,SimpleNamespace(spi=[],writes=a.writes[i:j],acks=a.acks[i:j]))
        (path/"cycles.json").write_text(json.dumps(a.spans[i:j]))
        for f in ("receipts.bin","arrivals.tsv","expected.txt"):
            assert (path/f).read_bytes()==(ref/f"fast/{g}/{f}").read_bytes()
    (dest/"reads.json").write_text(json.dumps(a.responses))
    (dest/"arm.json").write_text(json.dumps(result,indent=2))
    print(result)

if __name__=="__main__":
    run(Path(sys.argv[1]),int(sys.argv[2]),*map(Path,sys.argv[3:]))
