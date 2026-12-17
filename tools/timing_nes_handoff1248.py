# SPDX-License-Identifier: MIT
"""Check the existing SPI reservations. Charge all unused tail time as idle."""
from timing_nes_resume1247 import arm,collect,Path
import json
ROOT=Path("../probes/nes-window1248")
class Reserved(arm.Stream):
    idle=[]
    def begin(self,*args):
        super().begin(*args)
        # This bit is set by both complete recovery ACKs (sink.displayed).
        self.uc.mem_write(self.ctx+100,b"\1")
        self.uc.mem_write(self.symbols["cold1246"]+40,(2).to_bytes(4,"little"))
    def finish_direct(self,g):
        from run_nes_input_arm1192 import RECEIVER
        assert self.step()
        while self.bus:assert self.step()
        assert self.uc.mem_read(RECEIVER+8964,1)==b"\0"
        expect=(g-969).to_bytes(2,"little")
        assert self.uc.mem_read(RECEIVER+8930,2)==expect
        assert self.uc.mem_read(self.ctx+1404,2)==expect
        return True
    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40020018 and value==16 and self.active:
            a,u,tx,_=self.bus[0]
            left=arm.o.cycles(u)-self.now()
            if left>6:
                self.idle.append([self.g,tx[0],left])
                self.time+=left
        super().write(uc,kind,addr,size,value,user)

if __name__=="__main__":
    base=arm.Stream
    reference=arm.ELF
    arm.Stream=lambda *args:(base if arm.ELF==reference else Reserved)(*args)
    collect(ROOT,"link08",fixed_source=True)
    (ROOT/"idle.json").write_text(json.dumps(Reserved.idle))
