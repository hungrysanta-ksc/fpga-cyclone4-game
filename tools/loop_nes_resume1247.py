# SPDX-License-Identifier: MIT
"""Execute native_frames222 with the link's 64 KiB work area and a model of SPI and FatFs."""
from test_nes_runtime1246 import Live,P,D1,REGS,ROM,MENU,UC_HOOK_CODE,UC_ARM_REG_SP,zlib,struct,json
import test_nes_runtime1246 as lab


class Loop(Live):
    packets=146

    def count(self,u,pc,size,data):
        self.low=min(self.low,u.reg_read(UC_ARM_REG_SP))
        super().count(u,pc,size,data)

    def restore_menu(self):
        # BASE reconfiguration is an explicit precondition. Exercise the
        # linked load_rom path through classify and copy with its own FIL.
        self.menu=True
        path=0x2000a000
        self.uc.mem_write(path,b"/sd2snes/m3nu.bin\0")
        self.menu_steps=[]
        def mark(u,pc,size,name):
            self.menu_steps.append(name)
        for key in ("get_cic_state","dac_pause","dac_reset","readled","writeled","rdyled","spi_tx_sync","spi_tx","spi_txrx","fpga_set_features","printf","uart_putc","set_saveram_mask","set_saveram_base","set_rom_mask",
                    "fpga_set_213f","fpga_set_chipfeat","fpga_set_dac_boost","set_mapper",
                    "nes_menu_classify076","nes_return_copy_menu"):
            if key not in self.symbols and not key.startswith("nes_"):continue
            at=self.sym(key)&~1
            self.uc.hook_add(UC_HOOK_CODE,mark if key.startswith("nes_") else self.device,key,begin=at,end=at)
        size=self.invoke("load_rom",path,0xc00000,0)
        assert self.menu_steps==["nes_menu_classify076","nes_return_copy_menu"],self.menu_steps
        assert size==65536 and self.cart==MENU and not self.invoke("nes_return_failed")

    def play_all(self,feedback):
        self.low=0x20010000
        self.invoke("nes_diag_begin")
        # Entry is inside the diagnostic session started by the menu.
        self.uc.mem_write(self.sym("pending"),b"\1")
        if not getattr(self,"selected_profile",False):
            self.uc.mem_write(self.sym("nes_board_id"),b"\x7c")
        self.feedback=iter(bytes.fromhex(line) for line in feedback.read_text().splitlines())
        for key in ("native_transfer165","native_service165"):
            at=self.sym(key)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.transfer if key=="native_transfer165" else self.device,
                             key,begin=at,end=at)
        self.gen=905
        self.next_input()
        self.invoke("native_frames222",zlib.crc32(ROM))
        assert self.i==self.packets and self.mail==["7a00ff","7a07f801fe"]
        assert next(self.feedback,None) is None
        assert self.uc.mem_read(self.ctx,8)==bytes(8)
        assert self.uc.mem_read(self.ctx+1406,1)==b"\1"

    def next_input(self):
        self.index=0;self.prepared=False;self.retired=True
        self.blocks=[bytes.fromhex(b) for k,i,b in map(str.split,D1.read_text().splitlines()) if int(k)==self.gen]

    def transfer(self,u,pc,size,data):
        _,ptr,_,n=(u.reg_read(r) for r in REGS)
        opcode=u.mem_read(ptr,1)[0]
        super().transfer(u,pc,size,data)
        if opcode==224 and self.ack[0]==1 and self.index==len(self.blocks):
            self.gen+=1
            if self.gen<908:self.next_input()
            else:
                # The CPU menu is already open; inject the EXIT selection.
                u.mem_write(self.sym("ff3_menu_open"),b"\1")


if __name__=="__main__":
    out=P/"nes-window1247"
    lab.STACK=0x2000fd00
    a=Loop(out/"link07/candidate/image.elf")
    a.play_all(out/"bus01/feedback.txt")
    a.restore_menu()
    assert b"".join(a.acks)==(out/"run07/receipts.bin").read_bytes()
    stats=dict(stack=hex(lab.STACK),min_sp=hex(a.low),bss=hex(a.sym("__bss_end__")),
               margin=a.low-a.sym("__bss_end__"),frames=a.gen-905,blocks=a.token,mail=a.mail,loader=a.menu_steps,menu=len(a.cart))
    assert stats["margin"]>0
    (out/"loop.json").write_text(json.dumps(stats,indent=2))
    print(stats)
