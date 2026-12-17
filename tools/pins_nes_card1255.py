# SPDX-License-Identifier: MIT
"""Execute send_command_fast and its four CRC16 lanes against scripted SD pins."""
import binascii,sys,json
from pathlib import Path
from arm_nes_card1255 import Card,REGS,lab,crc7,ELF
from unicorn import UC_HOOK_MEM_READ,UC_HOOK_CODE

CMD=0x42418208
DAT0=0x42410220
DATA=0x40020810
DST=0x20025000

def lanes(data):
    digits=[n for v in data for n in (v>>4,v&15)]
    crc=[]
    for i in range(4):
        lane=bytes(sum(((digits[j+k]>>i)&1)<<(7-k) for k in range(8)) for j in range(0,1024,8))
        crc.append(binascii.crc_hqx(lane,0))
    return digits+[sum(((crc[i]>>j)&1)<<i for i in range(4)) for j in reversed(range(16))]

class Pins(Card):
    def __init__(self,sector,wait,fault="",elf=ELF):
        super().__init__(0,elf)
        self.low=lab.STACK
        self.uc.mem_map(0x40020000,4096)
        self.uc.mem_map(0x42418000,4096)
        self.wait=wait
        self.fault=fault
        self.sector=sector
        self.page=bytes(self.image[512*sector:512*(sector+1)])
        self.bits=lanes(self.page)
        if fault=="data":self.bits[300]^=1
        if fault.startswith("lane"):self.bits[-1]^=1<<int(fault[-1])
        self.stamps={}
        self.uc.hook_add(UC_HOOK_MEM_READ,self.pin,begin=0x40020000,end=0x42418fff)
        at=self.sym("get_and_check_datacrc")&~1
        self.uc.hook_add(UC_HOOK_CODE,self.mark,begin=at,end=at)
    def mark(self,u,pc,size,arg):
        self.stamps["crc_entry"]=self.insns
    def command(self,u,pc,size,arg):
        ptr,rsp,dst=(u.reg_read(r) for r in REGS[:3])
        cmd=bytes(u.mem_read(ptr,6))
        assert cmd==b"\x51"+self.sector.to_bytes(4,"big")+bytes([crc7(cmd[:5])])
        assert dst==DST
        r=bytearray([17,0,0,9,0])
        if self.fault=="wrong":r[0]=18
        if self.fault=="status":r[1]=128
        r.append(crc7(r))
        if self.fault=="crc":r[5]^=2
        self.cmd=[0]+[int(k) for v in r for k in f"{v:08b}"]
        self.dat=[1]*(48+self.wait)+[0]
        self.stamps["entry"]=self.insns
    def pin(self,u,access,addr,size,value,data):
        if addr==CMD:v=self.cmd.pop(0)
        elif addr==DAT0:v=self.dat.pop(0)
        elif addr==DATA:
            if len(self.bits)==1040:self.stamps["first"]=self.insns
            v=self.bits.pop(0)<<8
            if not self.bits:self.stamps["tail"]=self.insns
        else:return
        u.mem_write(addr,v.to_bytes(size,"little"))
    def check(self):
        self.invoke("nes_diag_begin")
        status=self.invoke("disk_read",0,DST,self.sector,1)
        total=self.insns
        assert not self.cmd and not self.dat and not self.bits
        assert bool(status)==bool(self.fault) and bool(self.invoke("nes_diag_sd_failed"))==bool(self.fault)
        if not self.fault:assert bytes(self.uc.mem_read(DST,512))==self.page
        return dict(self.stamps,total=total,status=status)

def profile(dest,elf=ELF):
    lab.STACK=0x2000fd00
    data={str(n):Pins(n,0,elf=elf).check() for n in (0,1,33,66,1070,1602,2063)}
    for count in (1,256,2048):data[f"busy{count}"]=Pins(66,count,elf=elf).check()
    for name in ("crc","status","wrong","data","lane0","lane1","lane2","lane3"):
        data[name]=Pins(66,0,name,elf).check()
    bare=Card(0,elf)
    bare.low=lab.STACK
    bare.invoke("nes_diag_begin")
    assert bare.invoke("disk_read",0,DST,66,1)==0
    data["stub"]=bare.insns
    data["charge"]=data["66"]["total"]-bare.insns
    print(data["66"],data["busy2048"])
    (dest/"pins.json").write_text(json.dumps(data,indent=2))

if __name__=="__main__":profile(*map(Path,sys.argv[1:]))
