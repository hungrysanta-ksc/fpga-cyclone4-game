# SPDX-License-Identifier: MIT
"""Run the same linked ARM main loop across cancelled and successful grants."""
from loop_nes_resume1247 import Loop, lab, P, REGS, json
from bus_nes_rejoin1249 import POLLS, Y
from unicorn.arm_const import UC_ARM_REG_SP
import sys

class Retry(Loop):
    packets=195
    polls=0
    stopped=False
    def __init__(self,elf):
        super().__init__(elf)
        self.files=[]
        self.sd=[]
    def device(self,u,pc,size,name):
        if name=="f_open":self.files.append([self.i,self.insns])
        if name.startswith("f_"):self.sd.append([self.i,name,self.insns,lab.STACK-u.reg_read(UC_ARM_REG_SP),u.reg_read(REGS[2]) if name=="f_read" else 0])
        super().device(u,pc,size,name)
    def reply(self,flags,*args):
        if args and self.i==97 and not self.stopped:
            self.polls+=1
            if self.polls==5:
                self.stopped=True
                self.statuses=[16,32,32,48,0]
                self.ack=bytes(12)
                self.gen=905
                self.token=0
                self.next_input()
                return self.base_reply(16)
        elif args and self.stopped:
            if self.i==194:
                self.polls+=1
                if self.polls==7+POLLS:flags=10
            args=(self.i-97,self.ack)
        return self.base_reply(flags,*args)
    def transfer(self,u,pc,size,data):
        _,ptr,_,n=(u.reg_read(r) for r in REGS)
        opcode=u.mem_read(ptr,1)[0]
        lab.Live.transfer(self,u,pc,size,data)
        if opcode==224 and self.index==len(self.blocks):
            if self.i in (48,145) and self.gen==905:
                self.gen+=1
                self.next_input()
            elif self.i==195:
                u.mem_write(self.sym("ff3_menu_open"),b"\1")

def run(elf,bus,out):
    lab.STACK=0x2000fd00
    a=Retry(elf)
    a.base_reply=lab.response
    lab.response=a.reply
    try:
        a.play_all(bus/"feedback.txt")
        assert a.polls==7+POLLS and a.stopped
        assert a.writes[:97]==a.writes[97:194]
        assert a.acks[:97]==a.acks[97:194]
        assert b"".join(a.acks[97:])==(Y/"test08/receipts.bin").read_bytes()
        assert a.spi==["".join(line.split()[1:]) for line in (bus/"wire.txt").read_text().splitlines()]
        a.restore_menu()
        assert a.cart==lab.MENU and a.token==34
    finally:lab.response=a.base_reply
    report=dict(margin=a.low-a.sym("__bss_end__"),polls=a.polls,mail=a.mail,
                disk=a.disk,files=a.files,events=len(a.sd),menu=a.menu_steps,packets=a.i,
                d2=a.token,stack=hex(a.low),bss=hex(a.sym("__bss_end__")))
    print(report)
    (out/"sd.json").write_text(json.dumps(a.sd))
    (out/"retry.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":
    out=P/"nes-window1249"
    run(out/"link02/candidate/image.elf",out/sys.argv[1],out)
