# SPDX-License-Identifier: MIT
"""Negative tests on the selected ELF. Keep stale ACKs and bad reads terminal."""
from test_nes_runtime1246 import Live,P,REGS
import json

class Reload(Live):
    def device(self,u,pc,size,name):
        if name=="f_read" and u.reg_read(REGS[2])==512:
            if self.fault=="short":self.data=self.data[:self.pos+511]
            if self.fault=="stale" and self.seeks:
                self.data=self.data[:self.pos]+bytes([self.data[self.pos]^1])+self.data[self.pos+1:]
        return super().device(u,pc,size,name)
def check(work,link='link07'):
    result={}
    for fault in ("status","crc","rom","short","stale","abort","ack","sram"):
        a=Reload(work/link/"candidate/image.elf",fault)
        if fault=="crc":a.spoil="crc"
        ok=a.boot()
        if fault=="status":assert not ok and len(a.spi)==1
        else:
            assert ok
            ok=a.play(905)
            if fault=="stale":
                assert ok and a.seeks==0
                ok=a.play(906)
                assert a.i==48 and a.seeks==1
        if fault=="sram":
            assert ok and not a.exit()
        else:
            assert not ok
            assert int.from_bytes(a.uc.mem_read(a.ctx+1392,4),"little")==int(fault=="stale")
            before=len(a.spi)
            assert not a.invoke("nes_runtime165_step",a.ctx) and len(a.spi)==before
        if fault in ("status","rom","crc"):assert not a.writes
        if fault=="abort":assert len(a.writes)==3
        if fault=="short":assert not a.writes
        if fault=="ack":assert a.writes[-1][0]==3
        result[fault]=dict(E1=len(a.writes),D2=a.token)
    (work/"fault.json").write_text(json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    check(P/"nes-window1247")
