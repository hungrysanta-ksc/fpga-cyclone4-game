# SPDX-License-Identifier: MIT
"""Use the same four D1 captures for a complete native_frames222 + FatFs run."""
import sys,json,zlib
from collections import Counter
from fat_nes_rejoin1249 import Disk,REGS,lab,UC_HOOK_CODE,ROM,MENU
from profile_nes_overlap1251 import ROOT,W
from stop_nes_rejoin1249 import trial
from bus_nes_rejoin1249 import POLLS

class Session(Disk):
    def next_input(self):
        self.index=0;self.prepared=False;self.retired=True
        self.blocks=self.groups[(2 if self.stopped else 0)+self.gen-905]

    def reply(self,flags,*args):
        if args and self.i==100 and not self.stopped:
            self.polls+=1
            if self.polls==5:
                self.stopped=True
                self.statuses=[16,32,32,48,0]
                self.ack=bytes(12)
                self.gen=905
                self.token=0
                self.next_input()
                self.start=self.insns
                return self.base_reply(16)
        elif args and self.stopped:
            if self.i==198:
                self.polls+=1
                if self.polls==7+POLLS:flags=10
            args=(self.i-100,self.ack)
        return self.base_reply(flags,*args)

    def transfer(self,u,pc,size,data):
        _,ptr,_,n=(u.reg_read(r) for r in REGS)
        op=u.mem_read(ptr,1)[0]
        if op==225 and self.i==100:self.first=self.insns-self.start
        lab.Live.transfer(self,u,pc,size,data)
        if op==224 and self.index==len(self.blocks):
            if self.i in (50,149) and self.gen==905:
                self.gen+=1
                self.next_input()
            elif self.i==199:u.mem_write(self.sym("ff3_menu_open"),b"\1")

    def exercise(self):
        self.low=0x20010000
        self.invoke("nes_diag_begin")
        self.uc.mem_write(self.sym("pending"),b"\1")
        if not getattr(self,"selected_profile",False):
            self.uc.mem_write(self.sym("nes_board_id"),b"\x7c")
        for name in ("native_transfer165","native_service165"):
            addr=self.sym(name)&~1
            self.uc.hook_add(UC_HOOK_CODE,self.transfer if name=="native_transfer165" else self.device,
                             name,begin=addr,end=addr)
        self.gen=905
        sizes=json.loads((W/"spi01/blocks.json").read_text())
        packets=iter(bytes.fromhex(r[3:])[:-2] for r in (W/"spi01/rx.txt").read_text().splitlines() if r.startswith("d1 "))
        self.groups=[[next(packets) for _ in page] for page in sizes]
        self.next_input()
        self.invoke("native_frames222",zlib.crc32(ROM))
        assert self.i==199 and self.stopped and self.token==33
        assert self.mail==["7a00ff","7a07f801fe"] and self.uc.mem_read(self.ctx,8)==bytes(8)
        for lead in (6,24):
            expected=b"".join((ROOT/f"chain01/fast-{lead}/{g}/receipts.bin").read_bytes() for g in (970,972))
            assert b"".join(self.acks[:-1])==expected
        self.restore_menu()
        assert self.cart==MENU
        return dict(packets=self.i,receipts=198,after_stop_insns=self.first,
                    sector_calls=dict(Counter(x[0] for x in self.sectors)),
                    menu_crc32=hex(zlib.crc32(self.cart)),mail=self.mail,
                    warning=self.uart.count(b"WARNING"),low_sp=hex(self.low))

def run(elf):
    lab.STACK=0x2000fd00
    a=Session(elf)
    a.base_reply=lab.response
    lab.response=a.reply
    try:return a.exercise()
    finally:lab.response=a.base_reply

if __name__=="__main__":
    new=ROOT/"link02/candidate/image.elf"
    results={}
    for tag,elf in [("ref",W.parent/"nes-window1249/link02/candidate/image.elf"),("fast",new)]:
        results[tag]=run(elf)
        print(tag,results[tag],flush=True)
    assert results["fast"]["after_stop_insns"]<results["ref"]["after_stop_insns"]
    results["stop"]=[trial(new,flag,bad,not bad) for flag,bad in [(16,False),(32,False),(16,True)]]
    (ROOT/"fat.json").write_text(json.dumps(results,indent=2))
