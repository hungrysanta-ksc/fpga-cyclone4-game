# SPDX-License-Identifier: MIT
"""Observe right-page stores and DMA addresses without modifying the timed firmware."""
from unittest.mock import patch
from pathlib import Path
import sys,subprocess
from run_nes_joint1290 import base,ROOT,PREV
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R1

old=base.old.prev.old
NM=ROOT.parents[1]/'.tools/arm-gnu-toolchain-13.3.rel1/arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-eabi/bin/arm-none-eabi-nm.exe'
WATCH="""
local src1290=0
emu.addMemoryCallback(function(a,v)
 if a==0x4302 then src1290=v elseif a==0x4303 then src1290=(src1290&255)+256*v end
end,emu.callbackType.write,0x4302,0x4303)
emu.addMemoryCallback(function(a,v)
 if v==1 then record(emu.getState(),'source1290',src1290) end
end,emu.callbackType.write,0x420b,0x420b)
"""
# Keep the standard checked -> dma -> enddma record order.
class Observe(old.Clocked):
    def monitor(self,*args):
        if not hasattr(self,'watch1290'):
            self.watch1290=True
            self.last1290={}
            def note(uc,addr,size,ctx):
                if self.peer.generation!=67:return
                value=uc.reg_read(UC_ARM_REG_R1)
                t=round(self.clock+3*self.insns*old.test.RATIO)
                if addr==self.mark:
                    print('prefix1290',t,value,flush=True)
                elif 2048<=value<3584:self.last1290[(value-2048)//64]=t
            for pc in (self.mark,self.store):
                self.uc.hook_add(UC_HOOK_CODE,note,begin=pc,end=pc)
        return super().monitor(*args)
    def call(self,name,args):
        ret=super().call(name,args)
        if name=='nes_runtime165_step' and self.peer.generation==67 and self.peer.rearmed:
            print('rows1290',*(self.last1290.get(i,0) for i in range(24)),flush=True)
        return ret

def main(name,mode):
    elf=ROOT/name/'front/row/literal/paced/merge/B03'/mode/'link/src/obj-nes-100/sd2snes.elf'
    symbols={v[-1]:int(v[0],16) for row in subprocess.check_output([NM,elf]).splitlines()
             if len(v:=row.split())==3}
    Observe.mark=symbols[b'prefix1290']
    Observe.store=symbols[b'map_word185']
    with patch.object(base,'ROOT',ROOT),patch.object(base,'PREV',PREV),patch.object(base,'GATE','budget1289'), \
         patch.object(old,'Clocked',Observe),patch.object(old,'CHECK',old.CHECK+WATCH):
        base.main(name,mode,'stagedwttrace')

if __name__=='__main__':main(*sys.argv[1:3])
