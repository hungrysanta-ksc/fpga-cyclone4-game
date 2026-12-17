# SPDX-License-Identifier: MIT
"""Run the linked receiver, cold producer, exit mailbox and SD copy on M4.
The SPI peer, FatFs device and menu SRAM are external devices in this test.
"""
import sys,struct,json,zipfile,zlib,binascii
from pathlib import Path
import run_nes_input_arm1192
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_R0,UC_ARM_REG_SP,UC_ARM_REG_XPSR
from run_nes_input_arm1192 import Receiver,REGS,SPI,RETURN,RECEIVER,D1
from arm_nes_restart1244 import response

P=Path(__file__).resolve().parents[2]/"probes"
MENU=zipfile.ZipFile(P/"nes-cart1160/NES-1160-DEBUG-SD-ROOT.zip").read("sd2snes/m3nu.bin")
VIDEO=0x20028000
RESIDENT=0x20030000
STACK=0x2003f000
ROM=(Path.home()/"Downloads/test/Super Mario Bros 3 (J).nes").read_bytes()
assert zlib.crc32(ROM)==0x5a04eed7 and zlib.crc32(MENU)==0xc014b571
def u16(x,i):return int.from_bytes(x[i:i+2],"little")
def u32(x,i):return int.from_bytes(x[i:i+4],"little")


class Live(Receiver):
    def __init__(self,path,fault=""):
        super().__init__(path)
        self.fault=fault
        self.ctx=self.sym("native_runtime165")
        self.i=0
        self.ack=bytes(12)
        self.statuses=[16,32,32,48,0]
        self.feedback=None;self.acks=[];self.ends=[];self.cost=0
        self.writes=[]
        self.cart=bytearray(len(MENU))
        self.menu=False
        self.mail=[]
        self.pos=self.reads=self.disk=self.seeks=0
        self.spi=[]
        self.uc.mem_write(SPI-16,b"\x01\x20\x70\x47")
        self.uc.mem_write(self.sym("selected_rom"),b"/selected.nes\0")
        for name in ("f_open","f_read","f_lseek","f_close","sram_writeblock","sram_readblock",
                     "nes_diag_observe","nes_checkpoint112","nes_diag_progress",
                     "nes_cf86_check094","nes_native165_bulk"):
            at=self.sym(name)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.device,name,begin=at,end=at)

    def sym(self,name):
        if name in self.symbols:return self.symbols[name]
        return next(val for key,val in self.symbols.items() if key.startswith((name+".lto_priv.",name+".constprop.")))

    def device(self,u,pc,size,name):
        x,y,n,d=(u.reg_read(r) for r in REGS)
        result=1
        if name=="f_open":
            path=bytes(u.mem_read(y,32)).split(b"\0")[0]
            assert path==(b"/sd2snes/m3nu.bin" if self.menu else b"/selected.nes"),path
            self.data=MENU if self.menu else ROM
            self.pos=0
            u.mem_write(x+12,struct.pack("<I",len(self.data)))
            result=0
        elif name=="f_lseek":
            self.seeks+=1;self.pos=y;u.mem_write(x+8,struct.pack("<I",y));result=0
        elif name=="f_read":
            block=self.data[self.pos:self.pos+n]
            if self.fault=="rom" and self.pos==16:block=bytes([block[0]^1])+block[1:]
            if self.fault=="short" and self.pos>262144 and n==16:block=block[:-1]
            u.mem_write(y,block)
            u.mem_write(d,struct.pack("<I",len(block)))
            self.pos+=len(block)
            u.mem_write(x+8,struct.pack("<I",self.pos))
            self.disk+=len(block);self.reads+=1
            result=0
        elif name=="f_close":result=0
        elif name.startswith("sram_"):
            at=y-0xc00000
            assert self.menu and 0<=at<=len(MENU)-n
            if name=="sram_writeblock":
                self.cart[at:at+n]=u.mem_read(x,n)
                if self.fault=="sram" and at+n==len(MENU):self.cart[-1]^=1
            else:u.mem_write(x,bytes(self.cart[at:at+n]))
            result=n
        elif name=="nes_native165_bulk":
            tx=bytes(u.mem_read(y,d))
            assert tx[0]==122 and tx[1]^tx[2]==255 and d in (3,5),tx
            self.mail.append(tx.hex())
            u.mem_write(n,b"\0\7\xf8")
        u.reg_write(UC_ARM_REG_R0,result)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

    def transfer(self,u,addr,size,userdata):
        _,ptr,dst,n=(u.reg_read(r) for r in REGS)
        tx=bytes(u.mem_read(ptr,n))
        if tx[0] not in (224,225):
            return super().transfer(u,addr,size,userdata)
        self.spi.append(tx.hex())
        self.ends.append(self.cost+self.insns)
        if tx[0]==224:
            if self.statuses:
                assert (tx[-2:]==b"\xa5Z")== (len(self.statuses)==3)
                rx=response(self.statuses.pop(0))
                if self.fault=="status":rx=rx[:-1]+bytes([rx[-1]^1])
            else:
                rx=response(2,self.i,self.ack)
        else:
            assert not self.statuses and binascii.crc_hqx(tx,65535)==0
            p=tx[1:-2]
            assert len(p)==16+u16(p,12)
            self.i+=1;self.writes.append(p)
            self.ack=bytes([int(p[0]==3),p[0]])+p[2:10]+b"\x65\x9a"
            self.acks.append(self.ack)
            if self.fault=="ack" and p[0]==3:self.ack=self.ack[:-1]+b"\0"
            if self.fault=="abort" and self.i==3:self.statuses=[16]
            rx=bytes(n)
        if tx[0]==224 and self.feedback is not None:
            actual=next(self.feedback)
            assert actual==rx,(actual.hex(),rx.hex())
            rx=actual
        u.mem_write(dst,rx)
        u.reg_write(UC_ARM_REG_R0,1)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

    def invoke(self,name,*args):
        self.events=[];self.insns=0
        u=self.uc
        for reg,val in zip(REGS,args):u.reg_write(reg,val)
        for j,v in enumerate(args[4:]):u.mem_write(STACK+4*j,struct.pack("<I",v))
        u.reg_write(UC_ARM_REG_SP,STACK);u.reg_write(UC_ARM_REG_LR,RETURN|1)
        u.reg_write(UC_ARM_REG_XPSR,1<<24)
        try:u.emu_start(self.sym(name)|1,RETURN+2,count=60000000)
        except Exception:
            print(name,hex(u.reg_read(UC_ARM_REG_PC)),self.index,self.i,self.disk)
            raise
        assert u.reg_read(UC_ARM_REG_PC)==RETURN,(name,self.insns,hex(u.reg_read(UC_ARM_REG_PC)))
        self.cost+=self.insns
        return u.reg_read(UC_ARM_REG_R0)

    def boot(self):
        self.invoke("nes_diag_begin")
        return self.invoke("nes_runtime165_begin",self.ctx,RECEIVER,VIDEO,self.sym("native_palette165"),
                           SPI|1,SPI-15,SPI-15,0,6000,RESIDENT,zlib.crc32(ROM),1)

    def play(self,g):
        self.gen=g;self.index=0;self.prepared=False;self.retired=True
        self.blocks=[bytes.fromhex(b) for k,i,b in map(str.split,D1.read_text().splitlines()) if int(k)==g]
        start=self.i
        for _ in range(len(self.blocks)+6):
            ok=self.invoke("nes_runtime165_step",self.ctx)
            if not ok or self.index==len(self.blocks):break
        print(g,ok,self.index,len(self.blocks),self.i-start,self.disk,self.seeks,self.insns,
              bytes(self.uc.mem_read(self.ctx+1400,12)).hex(),flush=True)
        return ok

    def exit(self):
        self.menu=True
        if not self.mail:
            self.uc.mem_write(self.sym("ff3_menu_open"),b"\1")
            assert self.invoke("ff3_play_step",0)==1
        assert self.mail==["7a00ff","7a07f801fe"],self.mail
        menu_path=0x2000a000
        self.uc.mem_write(menu_path,b"/sd2snes/m3nu.bin\0")
        # The caller must have restored the base FPGA before SD access.
        # Test the real menu classifier on the same file as load_rom().
        assert self.uc.mem_read(self.ctx+1406,1)==b"\1"
        handle=self.sym("file_handle")
        assert not self.invoke("f_open",handle,menu_path,1)
        assert self.invoke("nes_menu_classify076",menu_path+256)
        assert not self.invoke("f_close",handle)
        return self.invoke("nes_return_copy_menu",menu_path,0xc00000,0)



def emit(out,a):
    def txt(name,data):
        (out/name).write_text("".join(f"{len(b)} {b.hex(' ')}\n" for b in data))
    txt("wire.txt",map(bytes.fromhex,a.spi))
    canonical=[]
    for p in a.writes:
        if p[0]==7:
            assert p[20:32]==bytes([1,p[1]])+p[14:16]+p[10:12]+p[8:10]+p[16:20]
            p=p[:12]+bytes([4])+p[13:20]+p[32:]
        canonical.append(p)
    txt("expected.txt",[p+ack for p,ack in zip(canonical,a.acks,strict=True)])
    (out/"arrivals.tsv").write_text("".join(p[:20].hex()+"\t"+p[20:].hex()+"\n"
        if p[0]==7 else p.hex()+"\t\n" for p in canonical))
    (out/"receipts.bin").write_bytes(b"".join(a.acks))
    timing=[]
    for i,t in enumerate(a.spi):
        if t.startswith("e1"):
            timing.append([len(bytes.fromhex(t)),a.ends[i]-a.ends[i-1]])
    (out/"cycles.json").write_text(json.dumps(timing))


def trial(elf,out,feedback=None):
    a=Live(elf)
    if feedback:
        # Start in RUN with an older issued scroll waiting for its E0.
        # The fault is supplied at the drain, not at boot.
        a.statuses=[0]
        assert a.boot()
        a.uc.mem_write(a.sym("issue1229"),struct.pack("<IIHHB",VIDEO,71,44,45,3))
        a.uc.mem_write(RECEIVER+8930,struct.pack("<H",45))
        a.uc.mem_write(RECEIVER+8964,b"\1")
        a.uc.mem_write(a.ctx+48,struct.pack("<HH",6,5))
        a.uc.mem_write(VIDEO,b"\xa5"*8192)
        a.uc.mem_write(RESIDENT,b"\xa5"*4096)
        a.spi=[];a.ends=[]
        a.statuses=[16,32,32,48,0]
        a.feedback=iter(bytes.fromhex(line) for line in feedback.read_text().splitlines())
    else:assert a.boot()
    for g in range(905,908):
        assert a.play(g) and a.index==len(a.blocks)
        assert a.ack[0]==1 and u32(a.ack,4)==g-904 and u16(a.ack,8)==g-904
    if feedback:assert next(a.feedback,None) is None
    out.mkdir()
    emit(out,a)
    stats=dict(e1=len(a.writes),d2=a.token,menu_mail=[],file_bytes=a.disk,seeks=a.seeks)
    assert a.exit()==65536 and a.cart==MENU
    stats.update(menu_mail=a.mail,menu_crc=hex(zlib.crc32(a.cart)))
    (out/"trial.json").write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__=="__main__":
    trial(*map(Path,sys.argv[1:]))
