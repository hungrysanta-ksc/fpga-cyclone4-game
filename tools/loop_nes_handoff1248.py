# SPDX-License-Identifier: MIT
"""Enter the real ARM main loop. FatFs and reset to BASE are external."""
from loop_nes_resume1247 import Loop,lab,P,REGS,json
import sys

class Handoff(Loop):
    packets=98
    def transfer(self,u,pc,size,data):
        _,ptr,_,n=(u.reg_read(r) for r in REGS)
        opcode=u.mem_read(ptr,1)[0]
        lab.Live.transfer(self,u,pc,size,data)
        if opcode==224 and self.index==len(self.blocks):
            if self.i==48 and self.gen==905:
                self.gen+=1
                self.next_input()
            elif self.i==98:
                u.mem_write(self.sym("ff3_menu_open"),b"\1")

if __name__=="__main__":
    out=P/"nes-window1248"
    lab.STACK=0x2000fd00
    a=Handoff(out/sys.argv[1]/"candidate/image.elf")
    status=lab.response
    polls=[]
    def checked(flags,*args):
        if args and args[0]==97:
            polls.append(flags)
            if len(polls)==2:flags=10
        return status(flags,*args)
    lab.response=checked
    a.play_all(out/"bus02/feedback.txt")
    a.restore_menu()
    assert len(polls)==2
    assert b"".join(a.acks)==(out/"test02/receipts.bin").read_bytes()
    stats=dict(stack=hex(lab.STACK),min_sp=hex(a.low),bss=hex(a.sym("__bss_end__")),
               margin=a.low-a.sym("__bss_end__"),blocks=a.token,mail=a.mail,loader=a.menu_steps,menu=len(a.cart))
    assert stats["margin"]>0
    (out/sys.argv[1]/"loop.json").write_text(json.dumps(stats,indent=2))
    print(stats)
