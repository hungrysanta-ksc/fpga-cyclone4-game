# SPDX-License-Identifier: MIT
"""Replay the selected profile, ARM ROM loader and full tagged readback."""
from load_nes_menu1265 import Directory,Path,sys,json,UC_HOOK_CODE,REGS,install,ROM,zlib,hashlib
from arm_nes_live1264 import UC_ARM_REG_LR,UC_ARM_REG_PC,END,UC_ARM_REG_SP,UC_ARM_REG_XPSR,lab
from collections import Counter
from warm_nes_live1264 import First,ROOT,emit,SimpleNamespace
from fat_nes_rejoin1249 import Disk
from unicorn import UC_HOOK_MEM_READ
import re

def done(u,n):
    u.reg_write(REGS[0],n)
    u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))

def crc8(d):
    c=0
    for v in d:
        c^=v
        for _ in range(8):c=((c<<1)^(7 if c&128 else 0))&255
    return c

def identity(inputs):
    s=(inputs/"nes_rom_spi.sv").read_text()
    status=re.findall(r"snapshot<=\{8'h(..),flags",s)
    assert len(status)==2 and len(set(status))==1
    return int(status[0],16)

class Launch(First):
    unmetered=True
    def __init__(self,elf,inputs):
        lab.STACK=0x2000fd00
        super().__init__(210000,elf)
        self.ident=identity(inputs)
        self.f=0
        self.rom=bytearray()
        self.checked=0
        self.reading=None
        self.op=Counter()
        self.resume=[]
        self.capture=False
        u=self.uc

        u.mem_map(0x40013000,4096)
        u.mem_map(0x42260000,4096)
        u.mem_write(0x42260104,b"\1")
        u.mem_write(0x40013008,b"\2")
        for addr in (0x4240821c,0x42408220,0x4240023c):u.mem_write(addr,b"\1")
        def reset(u,access,addr,size,v,data):
            mode=u.mem_read(0x40020000,1)[0]&3
            u.mem_write(addr,(1-mode).to_bytes(size,"little"))
        u.hook_add(UC_HOOK_MEM_READ,reset,begin=0x42400200,end=0x42400200)
        for key in ("checkpoint_exchange","retail_write_page1054","snes_bootprint_center","delay_ms","nes_diag_fpga_pgm","nes_return_delay","delay_us","printf","uart_putc","rdyled"):
            if key in self.symbols:
                at=self.sym(key)&~1
                u.hook_add(UC_HOOK_CODE,self.sim,key,begin=at,end=at)

    def sim(self,u,pc,size,key):
        if key=="checkpoint_exchange":
            p,q=[u.reg_read(r) for r in REGS[:2]]
            tx=bytes(u.mem_read(p,13))
            assert tx[0]==89 and tx[12]==crc8(tx[:12]) and tx[1] in (0,2)
            reply=bytes([89,0 if 2 in self.resume else 3])+bytes(10)
            self.resume.append(tx[1])
            u.mem_write(q,reply+bytes([crc8(reply)]))
        if key=="retail_write_page1054":
            ptr,addr,n=[u.reg_read(r) for r in REGS[:3]]
            offset=len(self.rom)
            assert n==512 and addr==(offset if offset<262144 else 0x200000+offset-262144)
            data=bytes(u.mem_read(ptr,n))
            if offset>=262144:data=bytes(data[(j&~15)+2*(j&7)+((j>>3)&1)] for j in range(512))
            assert data==ROM[offset+16:offset+528]
            self.rom.extend(data)
        if key=="nes_diag_fpga_pgm":
            path=u.reg_read(REGS[0])
            assert path==self.sym("nes_board_file")
            u.mem_write(self.sym("fpga_config"),path.to_bytes(4,"little"))
        done(u,1)

    def device(self,u,pc,size,name):
        if name in ("nes_cf86_check094","native_service165"):return
        if name=="nes_native165_bulk" and u.reg_read(REGS[3])==20:
            assert bytes(u.mem_read(u.reg_read(REGS[1]),20))==b"\xe0"+bytes(19)
            u.mem_write(u.reg_read(REGS[2]),lab.response(0))
            return done(u,1)
        return Disk.device(self,u,pc,size,name)

    def observe(self,u,pc,size,arg):
        _,tx,rx,_=(u.reg_read(r) for r in REGS)
        data=bytes(u.mem_read(tx,8))
        op=data[0]
        self.op[op]+=1
        if self.capture and op==0x73:
            u.mem_write(rx,bytes([0,0xe6,3,0,0,0,0,3]))
            return done(u,1)
        if self.capture and op==0x70:
            return super().observe(u,pc,size,arg)
        if op==0x70:
            rep=bytes([0,0xe5,int(self.f!=134),0,0,0,0,0])
        else:
            n=int.from_bytes(data[1:4],"big")
            b=data[4]
            assert data[5]==255-b and data[7]==165 and data[6]==crc8(data[:6])
            rep=bytes([0,self.ident,0 if self.f==3 else self.f,0])+len(self.rom).to_bytes(3,"big")+b"\0"
            if self.fast and self.f==0:rep=rep[:4]+bytes(4)
            if op==0x60:
                assert self.f==0 and n==0 and b==(3 if self.fast else 2),(n,b)
                self.f=3 if self.fast else 1
            elif op==0x61:
                assert self.f==1 and n==len(self.rom)
                self.rom.append(b)
                if n%65536==0:print("write",n,flush=True)
            elif op==0x62:
                assert self.f==(3 if self.fast else 1) and n==len(self.rom)==len(ROM)-16 and self.rom==ROM[16:]
                self.f=130 if self.fast else 2
            elif op==0x66:
                assert self.f==2 and n==0
                self.f=34
            elif op==0x67:
                assert self.f==34 and n==self.checked and self.reading is None
                self.reading=n
                if n%65536==0:print("read",n,flush=True)
            elif op==0x6a:
                i=self.reading
                rep=bytes([0,self.ident,98,self.rom[i]])+i.to_bytes(3,"big")+b"\0"
            elif op==0x68:
                assert n==self.reading==self.checked and b==self.rom[n]
                self.checked+=1
                self.reading=None
            elif op==0x69:
                assert self.f==34 and n==len(self.rom)==self.checked
                self.f=130
            elif op==0x63:
                assert self.f==130 and n==len(self.rom)
                self.f=134
            else:assert op==0x65,(hex(op),n,b)
        u.mem_write(rx,rep)
        done(u,1)

    def begin(self,menu):
        u=self.uc
        request=(menu/"1.req").read_bytes()
        assert request[0]==1 and request[8:11]==bytes((0,0,2))
        name=(menu/"10.out").read_bytes()[263:].split(b"\0")[0]
        path=self.sym("file_lfn")
        u.mem_write(path,b"/"+name+b"\0")
        print("path",name,flush=True)
        assert self.invoke("nes_menu_select_rom",path)
        assert Directory.selection(self)==json.loads((menu/"selection.json").read_bytes())["profile"]
        self.invoke("snes_reset",1)
        self.invoke("nes_diag_begin")
        u.mem_write(self.sym("pending"),b"\1")
        u.mem_write(self.sym("phase094"),b"\1")


    string=Directory.string

    def run(self):
        u=self.uc
        self.stage="prepare_rom893"
        self.events=[];self.insns=0
        u.reg_write(REGS[0],0x2000fe00)
        u.reg_write(REGS[1],0x2000fe01)
        u.reg_write(UC_ARM_REG_SP,lab.STACK)
        u.reg_write(UC_ARM_REG_LR,END|1)
        u.reg_write(UC_ARM_REG_XPSR,1<<24)
        pc=self.sym(self.stage)
        try:
            for _ in range(70):
                u.emu_start(pc|1,END+2,count=30000000)
                pc=u.reg_read(UC_ARM_REG_PC)
                if pc==END:break
                if self.pending:self.irq(u)
                assert self.insns<2000000000
            assert pc==END
            self.cost+=self.insns
            return u.reg_read(REGS[0])
        finally:print("end",hex(u.reg_read(UC_ARM_REG_PC)),self.insns,len(self.sectors),self.op,self.f,flush=True)

    def frames(self,out):
        # Keep CPU RAM and FatFs from prepare_rom. The native input is a
        # recording of gameplay, not a recording of the reset/title sequence.
        self.capture=True
        self.statuses=[0]
        replies=(ROOT/"bus01/feedback.txt").read_text().splitlines()
        assert [bytes.fromhex(line)[2] for line in replies[:5]]==[16,32,32,48,0]
        self.feedback=iter(map(bytes.fromhex,replies[4:]))
        for key in ("native_transfer165","native_service165"):
            at=self.sym(key)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.transfer if key=="native_transfer165" else self.device,
                             key,begin=at,end=at)
        self.gen=905
        self.next_input()
        self.base_reply=lab.response
        lab.response=self.reply
        try:self.invoke("native_session165",zlib.crc32(ROM))
        finally:lab.response=self.base_reply
        print("frame",self.i,self.token,self.op,len(self.sectors),self.uc.mem_read(self.sym("phase094"),1).hex(),self.uc.mem_read(self.ctx+1400,12).hex())
        assert self.i==195 and self.stopped and self.token==34,(self.i,self.token,self.mail)
        assert next(self.feedback,None) is None
        assert self.writes[:97]==self.writes[97:194] and self.acks[:97]==self.acks[97:194]
        assert self.mail==["7a00ff","7a07f801fe"]
        out.mkdir(exist_ok=True)
        emit(out,SimpleNamespace(spi=[],writes=self.writes[97:],acks=self.acks[97:]))
        for name in ("arrivals.tsv","receipts.bin"):
            assert (out/name).read_bytes()==(ROOT/"final/warm"/name).read_bytes()

def main(root,inputs,board,lead,out,mode="debug"):
    a=Launch(out.parent/mode/"candidate/image.elf",inputs)
    a.fast=mode=='release'
    install(a,board)
    a.begin(root/f"ui{lead}")
    if a.fast:assert a.invoke("retail_stage1054",a.sym("file_lfn"),0x20024000)
    assert a.run()==1
    assert a.checked==(0 if a.fast else len(ROM)-16) and a.f==130
    assert a.invoke("nes_rom_verified_start",0,len(a.rom)) and a.f==134
    assert a.invoke("nes_restore_boot_battery") and a.resume==[0,2,0]
    a.frames(out.with_suffix(""))
    out.write_text(json.dumps(dict(packets=a.i,stopped=a.stopped,loaded=len(a.rom),mode=mode,ops=a.op,verified=a.checked,crc=hex(zlib.crc32(a.rom)),sectors=len(a.sectors))))
if __name__=="__main__":main(*map(Path,sys.argv[1:4]),int(sys.argv[4]),Path(sys.argv[5]),*sys.argv[6:])
