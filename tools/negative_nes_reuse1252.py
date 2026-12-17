# SPDX-License-Identifier: MIT
"""A display STOP must not authorize a new ROM, new page or partial read."""
import json,struct,zlib
from fat_nes_reuse1252 import ROOT,LINK,lab,REGS,ROM

class Reload(lab.Live):
    def device(self,u,pc,size,name):
        if name=="f_read" and self.i==97:
            n=u.reg_read(REGS[2])
            if self.fault=="new" and self.pos==16:
                # A new begin must re-read even the PRG of the same size/file.
                self.hit=True
                self.data=self.data[:16]+bytes([self.data[16]^1])+self.data[17:]
            if self.fault=="header" and n==16:
                self.hit=True
                self.data=self.data[:15]+bytes([self.data[15]^1])+self.data[16:]
            if self.fault=="table" and self.seeks>self.before and n==512:
                self.hit=True
                index=(self.pos-16-ROM[4]*16384)//512
                addr=lab.VIDEO+2304+4*index
                u.mem_write(addr,bytes([u.mem_read(addr,1)[0]^1]))
            if self.fault in ("page","short_page") and self.seeks>self.before and n==512:
                self.hit=True
                at=self.pos+511
                if self.fault=="page":
                    self.data=self.data[:at]+bytes([self.data[at]^1])+self.data[at+1:]
                else:self.data=self.data[:at]
        super().device(u,pc,size,name)

def test(fault):
    a=Reload(ROOT/LINK/"candidate/image.elf",fault)
    original=lab.response
    polls=0
    def reply(flags,*args):
        nonlocal polls
        if args and a.i==97:
            polls+=1
            if polls==5:
                a.statuses=[16,32,32,48,0]
                return original(16)
        return original(flags,*args)
    lab.response=reply
    try:
        a.hit=False
        assert a.boot() and a.play(905) and a.play(906)
        assert a.i==97 and polls==5
        # The producer can reuse only the checksum table, never a resident slot.
        chr_start=16+ROM[4]*16384
        checks=b"".join(struct.pack("<I",zlib.crc32(ROM[i:i+512],0xffffffff)^0xffffffff)
                        for i in range(chr_start,len(ROM),512))
        assert len(checks)==1024 and a.uc.mem_read(lab.VIDEO+2304,1024)==checks
        a.before=a.seeks
        a.ack=bytes(12)
        if fault=="new":
            a.statuses=[16,32,32,48,0]
            assert a.boot()
        start=a.disk
        assert not a.play(905) and a.hit and a.i==97
        assert not a.invoke("nes_runtime165_step",a.ctx) and a.i==97
        if fault=="new":assert a.disk-start==len(ROM)
        return dict(bytes=a.disk-start,new_packets=a.i-97)
    finally:lab.response=original

if __name__=="__main__":
    results={k:test(k) for k in ("header","page","short_page","new","table")}
    print(results)
    (ROOT/"negative.json").write_text(json.dumps(results,indent=2))
