# SPDX-License-Identifier: MIT
"""Run firmware FatFs against an in-memory FAT16 sector device. No SD writes."""
import struct,sys
import run_nes_input_arm1192
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R0
from loop_nes_rejoin1249 import Retry,lab,P,REGS,json
from test_nes_runtime1246 import ROM,MENU
from collections import Counter

def volume():
    # One sector per cluster. Make ROM data non-contiguous.
    card=bytearray(8192*512)
    card[0:3]=b"\xeb\x3c\x90"
    struct.pack_into("<HBHBHHBHHH",card,11,512,1,1,1,512,8192,248,32,32,64)
    card[54:62]=b"FAT16   "
    card[510:516]=b"\x55\xaa\xf8\xff\xff\xff"
    def link(i,j):struct.pack_into("<H",card,512+2*i,j)
    def base(i):return (65+i-2)*512
    def add(offset,name,first,data):
        struct.pack_into("<11sB14xHI",card,offset,name,32 if data else 16,first,len(data))
        link(first,65535)
        for ix,pos in enumerate(range(0,len(data),512)):
            i=first+ix*2
            if ix:link(i-2,i)
            link(i,65535)
            chunk=data[pos:pos+512]
            card[base(i):base(i)+len(chunk)]=chunk
    add(33*512,b"SELECTEDNES",3,ROM)
    add(33*512+32,b"SD2SNES    ",2,b"")
    add(base(2),b"M3NU    BIN",2000,MENU)
    return card

class Disk(Retry):
    delay_us=1000
    def __init__(self,elf):
        super().__init__(elf)
        self.image=volume()
        self.sectors=[];self.uart=bytearray();self.empty=0
        self.uc.mem_write(self.sym("FatFs"),struct.pack("<I",self.sym("fatfs")))
        for key in ("uart_putc","disk_read","disk_write","disk_status","disk_initialize","disk_ioctl"):
            at=self.sym(key)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.device,key,begin=at,end=at)
    def device(self,u,pc,size,name):
        if name.startswith("f_"):
            if name=="f_open":self.files.append([self.i,self.insns])
            self.sd.append([self.i,name,self.insns,lab.STACK-u.reg_read(UC_ARM_REG_SP)])
            return # continue into linked FatFs
        if name=="uart_putc":self.uart.append(u.reg_read(REGS[0])&255)
        if name=="nes_native165_bulk" and self.i<195:
            assert u.reg_read(REGS[3])==3
            self.empty+=1
            u.mem_write(u.reg_read(REGS[2]),b"\x00\x00\xff")
            u.reg_write(UC_ARM_REG_R0,1)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
            return
        if not name.startswith("disk_"):
            return super().device(u,pc,size,name)
        if name=="disk_read":
            drive,dst,sector,n=(u.reg_read(r) for r in REGS)
            assert not drive and 0<n<=128 and sector+n<=8192
            data=bytes(self.image[sector*512:(sector+n)*512])
            u.mem_write(dst,data)
            self.disk+=len(data)
            self.sectors.append((self.i,sector,n,lab.STACK-u.reg_read(UC_ARM_REG_SP)))
            elapsed=len(self.sectors)*self.delay_us//10000
            u.mem_write(self.sym("ticks"),struct.pack("<I",elapsed))
        else:assert name in ("disk_initialize","disk_status"),name
        u.reg_write(UC_ARM_REG_R0,0)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

def run(out,delay,link):
    elf=out/link/"candidate/image.elf"
    lab.STACK=0x2000fd00
    a=Disk(elf)
    a.delay_us=delay
    a.base_reply=lab.response
    lab.response=a.reply
    try:
        a.play_all(out/"bus01/feedback.txt")
        a.restore_menu()
        assert a.cart==MENU and a.token==34 and a.stopped
        assert a.spi==["".join(line.split()[1:]) for line in (out/"bus01/wire.txt").read_text().splitlines()]
    finally:
        lab.response=a.base_reply
        print(a.i,a.files,len(a.sectors),a.sectors[-3:],hex(a.low),a.mail,flush=True)
    result=dict(uart=len(a.uart),warning=a.uart.count(b"WARNING"),empty=a.empty,reads=len(a.sectors),delay_us=delay,bytes=a.disk,counts=dict(Counter(x[0] for x in a.sectors)),
                sp=hex(a.low),margin=a.low-a.sym("__bss_end__"),menu=a.menu_steps)
    print(result)
    (out/link/f"fat{delay}.json").write_text(json.dumps(result,indent=2))
if __name__=="__main__":
    run(P/"nes-window1249",int(sys.argv[2]),sys.argv[1])
