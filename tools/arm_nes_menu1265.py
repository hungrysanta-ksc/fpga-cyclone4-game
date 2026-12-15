# SPDX-License-Identifier: MIT
"""Exercise the linked menu switch, directory reader and .nes profile selection."""
from menu_nes_live1264 import Base,lab,json,Path,sys,UC_HOOK_CODE,REGS,RXNE
from arm_nes_live1264 import END,UC_ARM_REG_PC
from unicorn.arm_const import UC_ARM_REG_R5,UC_ARM_REG_R6
from arm_nes_live1264 import DAT0,crc7,lanes
from collections import Counter
from unicorn import UC_HOOK_MEM_READ

class Directory(Base):
    def __init__(self,src):
        lab.STACK=0x2000fd00
        super().__init__(json.loads((src/"tick.json").read_text())["next_tick"])
        u=self.uc
        u.mem_write(0x20000000,(src/"arm.ram").read_bytes())
        self.cart=bytearray(0x400000)
        self.cart[:65536]=(src/"menu.bin").read_bytes()
        assert self.cart[:65536]==lab.MENU
        self.menu=True
        self.i=199
        self.box=bytearray(256)
        self.bus=Counter()
        self.commands=[]
        self.streaming=False
        self.log=[]
        self.visual=0
        self.cmdaddr=None
        self.entry=0
        # The input follows PA0 when the MCU drives reset low.
        def reset(u,access,addr,size,v,data):
            mode=u.mem_read(0x40020000,1)[0]&3
            assert mode<=1 and not (u.mem_read(0x40020014,1)[0]&1)
            u.mem_write(addr,(1-mode).to_bytes(size,"little"))
        u.hook_add(UC_HOOK_MEM_READ,reset,begin=0x42400200,end=0x42400200)
        for pc in (0x80213a6,0x8021394,0x8027a48,0x8026b16,0x802691e,0x8026c38,0x802621a):
            u.hook_add(UC_HOOK_CODE,self.trap,begin=pc,end=pc)
        for name in ("rdyled","printf","uart_putc","write_report893.isra.0"):
            if name in self.symbols:
                at=self.sym(name)&~1
                u.hook_add(UC_HOOK_CODE,self.device,name,begin=at,end=at)

    def command(self,u,pc,size,arg):
        ptr,_,dst=(u.reg_read(r) for r in REGS[:3])
        raw=bytes(u.mem_read(ptr,6))
        cmd=raw[0]&63
        sector=int.from_bytes(raw[1:5],"big")
        assert crc7(raw[:5])==raw[5] and not self.response_bits and not self.wait,raw.hex()
        self.commands.append((cmd,sector))
        if cmd==12:
            assert self.streaming and not dst
            self.streaming=False
        elif cmd==17:
            assert not self.streaming
            return super().command(u,pc,size,arg)
        else:
            assert cmd==18 and not self.streaming and self.remaining==(sector,dst),self.commands
            self.streaming=True
            self.remaining=None
            self.sectors.append((self.i,sector,1,0))
            self.bits=lanes(self.image[sector*512:(sector+1)*512])
            self.unread=1040
            self.wait=49
        r=bytes([cmd,0,0,9,0])
        self.cmd=int.from_bytes(r+bytes([crc7(r)]),"big")
        self.response_bits=49

    def pin(self,u,access,addr,size,value,arg):
        if addr==DAT0 and not self.wait:
            u.mem_write(addr,(1).to_bytes(size,"little"))
            return
        super().pin(u,access,addr,size,value,arg)
        # Legacy menu reads clock out CRC bits without GPIO sampling.
        if self.streaming and self.unread==16:self.unread=0

    def trap(self,u,pc,size,arg):
        assert pc==self.target,(hex(pc),hex(self.target),self.box[:18])
        self.entry=pc
        u.reg_write(UC_ARM_REG_PC,END|1)

    def select(self,u,access,addr,size,v,arg):
        if v==16 and self.cs:
            op=self.cs[0]
            self.bus[op]+=1
            if op==0xd0:
                assert len(self.cs)==3 and self.cs[2]==42
                self.cmdaddr=self.cs[1]
            elif op==0xd2:
                assert len(self.cs)==3
                self.box[self.cmdaddr]=self.cs[1]
            elif op==0xd1:assert len(self.cs)==2
            else:assert op in (0,0x88,0x98),hex(op)
        super().select(u,access,addr,size,v,arg)

    def exchange(self,u,access,addr,size,v,arg):
        assert self.cs is not None and self.reply_byte in (None,0)
        self.cs.append(v&255)
        op=self.cs[0]
        self.reply_byte=0
        if len(self.cs)>1:
            if op==0xd1:
                self.reply_byte=self.box[self.cmdaddr]
                self.cmdaddr+=1
            elif op in (0x88,0x98):
                assert 0<=self.addr<len(self.cart)
                if op==0x98:self.cart[self.addr]=v&255
                else:self.reply_byte=self.cart[self.addr]
                if self.addr in range(0x3fff00,0x3fff04) and op==0x88:self.visual+=1
                self.addr+=1
        u.mem_write(RXNE,b"\1")

    def section(self,pc,target):
        # Inlined cases in the pinned 1258 link. Keep main's 440-byte frame.
        key=f"main_{pc:x}"
        self.symbols[key]=pc
        self.target=target
        self.entry=0
        lab.STACK=0x20010000-440
        try:self.invoke(key)
        finally:lab.STACK=0x2000fd00
        assert self.entry==target
        self.log.append([key,hex(target),self.insns])

    def release(self):
        u=self.uc
        assert u.mem_read(self.sym("pending"),1)==b"\1"
        assert not self.invoke("nes_return_failed")
        # The 1264 harness enters within native_frames222. Supply the caller's
        # success after verified BASE programming and readback. No SD log writes.
        u.mem_write(self.sym("safe_to_reload"),b"\1")
        u.mem_write(self.sym("CFG"),bytes(u.mem_read(self.sym("CFG_DEFAULT"),181)))
        self.invoke("snes_reset",1)
        self.invoke("sram_writelong",0x12345678,0xffff00)
        u.reg_write(UC_ARM_REG_R6,self.sym("pending"))
        u.reg_write(UC_ARM_REG_R5,65536)
        self.section(0x8026884,0x802691e)
        self.invoke("snes_reset",0)
        self.section(0x8026ac8,0x8026b16)
        assert self.visual==2048 and self.box[2]==85
        assert not u.mem_read(self.sym("pending"),1)[0]

    def dispatch(self,request):
        self.box[:32]=request[:32]
        self.cart[0x3f0000:0x3f0100]=request[32:]
        assert len(request)==288
        cmd=self.box[0]
        assert cmd in (1,10,27)
        self.uc.reg_write(UC_ARM_REG_R5,cmd)
        self.section(0x8026b62,{1:0x8026c38,27:0x8027a48,10:0x8026b16}[cmd])
        if cmd==1:
            assert self.streaming and self.string("selected_rom")=="/SELECTED.NES"
            assert self.string("nes_board_file")=="/sd2snes/nes-m4b.bi3"
            assert self.uc.mem_read(self.sym("nes_board_id"),1)==b"\x95"
            self.section(0x8021280,0x80213a6)
            assert not self.streaming and self.uc.mem_read(self.sym("pending"),1)==b"\1"
        return self.box[2]

    def selection(self):
        fields={"nes_board_id":1,"nes_cart_battery":1,"nes_cart_bytes":4,
                "nes_prg_bytes":4,"nes_trainer":1,"nes_nr_vertical":1}
        profile={k:int.from_bytes(self.uc.mem_read(self.sym(k),n),"little") for k,n in fields.items()}
        profile.update(selected_rom=self.string("selected_rom"),nes_board_file=self.string("nes_board_file"))
        return profile

    def string(self,name):
        return bytes(self.uc.mem_read(self.sym(name),256)).split(b"\0")[0].decode()
