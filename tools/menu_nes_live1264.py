# SPDX-License-Identifier: MIT
"""Reconfigure BASE from the same FAT16 volume, test token, then copy and verify menu."""
import struct,json,sys,zipfile,hashlib,zlib
from pathlib import Path
from arm_nes_live1264 import Run,lab,exercise,REGS
from arm_nes_live1264 import UC_ARM_REG_PC,UC_ARM_REG_XPSR,UC_HOOK_CODE
from unicorn import UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ

PATH=b"/sd2snes/fpga_base.bi3"
PINS=0x40020418
SELECT=0x40020018
DR=0x4001300c
RXNE=0x42260100

def expand(blob):
    it=iter(blob)
    out=bytearray()
    for c in it:
        if c==155:out.append(next(it))
        elif c in (91,119):
            v,n=next(it),next(it)
            if c==119:n+=256*next(it)
            assert n
            out.extend(bytes([v])*n)
        else:out.append(c)
    return bytes(out)

def install(card):
    with zipfile.ZipFile(lab.P/"nes-cart1160/NES-1160-DEBUG-SD-ROOT.zip") as f:
        data=f.read(PATH[1:].decode())
    short=b"FPGA_B~1BI3"
    checksum=0
    for c in short:checksum=(c+(checksum>>1)+((checksum&1)<<7))&255
    name=PATH.split(b"/")[-1].decode().encode("utf-16le")
    assert len(name)==26
    at=65*512+32
    card[at:at+32]=b"A"+name[:10]+bytes([15,0,checksum])+name[10:22]+bytes(2)+name[22:]
    first=2400
    struct.pack_into("<11sB14xHI",card,at+32,short,32,first,len(data))
    for i in range(0,len(data),512):
        j=first+i//512
        assert card[512+2*j:514+2*j]==bytes(2)
        struct.pack_into("<H",card,512+2*j,65535 if i+512>=len(data) else j+1)
        block=data[i:i+512]
        offset=(63+j)*512
        card[offset:offset+len(block)]=block
    return expand(data)

class Base(Run):
    def __init__(self,offset,*args):
        super().__init__(offset,*args)
        self.expected=install(self.image)
        self.cfg=self.pulses=self.extra=0
        self.din=None
        self.cs=None
        self.addr=None
        self.write=self.read=0
        self.program=[]
        self.reply_byte=None
        u=self.uc
        # Unicorn 2.1.4 carries a stale Thumb IT predicate past two loads
        # at this backward branch. Decode just the B.n without touching
        # the pin value or the following SUBS / compare / timeout.
        at=(self.sym("nes_diag_pin_wait")&~1)+0x58
        assert u.mem_read(at-10,12).hex()=="0cbfd9f81c32d8f83c32e6e7"
        def branch(u,pc,size,arg):
            u.reg_write(UC_ARM_REG_XPSR,u.reg_read(UC_ARM_REG_XPSR)&~0x0600fc00)
            u.reg_write(UC_ARM_REG_PC,pc-48+1)
        u.hook_add(UC_HOOK_CODE,branch,begin=at,end=at)
        u.mem_map(0x40013000,4096)
        u.mem_map(0x42260000,4096)
        u.mem_write(RXNE+4,b"\1")
        u.mem_write(0x40013008,b"\2")
        u.mem_write(0x4240821c,b"\1")
        u.mem_write(0x42408220,b"\1")
        for addr,fn in ((PINS,self.clock_pin),(SELECT,self.select),(DR,self.exchange)):
            u.hook_add(UC_HOOK_MEM_WRITE,fn,begin=addr,end=addr)
        u.hook_add(UC_HOOK_MEM_READ,self.receive,begin=DR,end=DR)

    def device(self,u,pc,size,name):
        if self.menu and name in ("sram_readblock","sram_writeblock","spi_tx_sync"):return
        super().device(u,pc,size,name)

    def clock_pin(self,u,access,addr,size,v,arg):
        if v&0x1000000:
            self.din=(v>>8)&1
        elif v==512:
            if self.pulses<len(self.expected)*8:
                assert self.din==((self.expected[self.pulses//8]>>(self.pulses%8))&1),self.pulses
                self.din=None
                self.pulses+=1
            else:
                self.extra+=1
                if self.extra==3:u.mem_write(0x4240023c,b"\1")
        elif v==512<<16:self.cfg+=1

    def select(self,u,access,addr,size,v,arg):
        if v&0x20000:
            self.program.append((v>>1)&1)
        if v==16<<16:
            assert self.cs is None
            self.cs=bytearray()
        elif v==16 and self.cs is not None:
            if self.cs and self.cs[0]==0:
                assert len(self.cs)==4
                self.addr=int.from_bytes(self.cs[1:],"big")-0xc00000
            self.cs=None

    def exchange(self,u,access,addr,size,v,arg):
        # TX-only writes need TXE, not an RX drain. The firmware drains
        # the dummy RX byte before reading a response.
        assert self.cs is not None and self.reply_byte in (None,0)
        pending=self.reply_byte
        self.cs.append(v&255)
        cmd=self.cs[0]
        self.reply_byte=0
        if len(self.cs)>1 and cmd in (0xf0,0x88):assert pending is None
        if len(self.cs)>1 and cmd==0xf0:
            assert self.extra==3 and len(self.cs)==2
            self.reply_byte=0xa5
        if len(self.cs)>1 and cmd in (0x98,0x88):
            assert 0<=self.addr<len(self.cart)
            if cmd==0x98:
                assert self.addr==self.write
                self.cart[self.addr]=v&255
                self.write+=1
            else:
                assert self.addr==self.read<self.write
                self.reply_byte=self.cart[self.addr]
                self.read+=1
            self.addr+=1
        u.mem_write(RXNE,b"\1")

    def receive(self,u,access,addr,size,v,arg):
        assert self.reply_byte is not None
        u.mem_write(addr,self.reply_byte.to_bytes(size,"little"))
        self.reply_byte=None
        u.mem_write(RXNE,b"\0")

    def restore_menu(self):
        start=len(self.sectors)
        path=0x2000a100
        self.uc.mem_write(path,PATH+b"\0")
        assert self.invoke("nes_diag_fpga_pgm",path)==1
        assert self.program[-2:]==[0,1] and self.pulses==8*len(self.expected)
        assert self.extra==3 and self.cfg==self.pulses+4
        assert self.invoke("configured",path)==1
        assert int.from_bytes(self.uc.mem_read(0x40013008,4),"little")&0x82==2
        assert self.invoke("fpga_test")==0xa5
        n=len(self.sectors)
        print("BASE",n-start,self.pulses,flush=True)
        super().restore_menu()
        assert self.read==self.write==65536 and not self.invoke("nes_return_failed")
        self.menu_steps.append(dict(base_sectors=n-start,base_bytes=len(self.expected),
            sha256=hashlib.sha256(self.expected).hexdigest(),token=165,menu_sectors=len(self.sectors)-n,
            write=self.write,read=self.read))

if __name__=="__main__":
    lab.STACK=0x2000fd00
    a=Base(int(sys.argv[2]))
    try:
        if sys.argv[1]=="probe":
            a.invoke("nes_diag_begin")
            a.uc.mem_write(a.sym("pending"),b"\1")
            a.restore_menu()
        else:exercise(a,Path(sys.argv[1]))
    finally:print(a.stage,a.program,a.cfg,a.pulses,a.extra,a.read,a.write,a.cs and a.cs[:4],len(a.sectors),flush=True)
