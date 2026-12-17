# SPDX-License-Identifier: MIT
"""Observe intermediate ARM masks without changing the baseline link."""
import csv
import subprocess
from unittest.mock import patch
import run_nes_slots1297 as run
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R2, UC_ARM_REG_R3
from stage_nes_slots1296 import ROOT as BASE, SUB
from stage_nes_slots1297 import ROOT

def main(name):
    rt=run.base.runtime
    out=ROOT/name
    src=BASE/'both'/SUB
    nm=next((ROOT.parent.parent/'.tools/arm-gnu-toolchain-13.3.rel1').rglob('arm-none-eabi-nm.exe'))
    text=subprocess.check_output([nm,src/'release/link/src/obj-nes-100/sd2snes.elf'],text=True)
    sym={v[2]:int(v[0],16) for line in text.splitlines() if len(v:=line.split())==3}
    orig=rt.Clocked.monitor
    def read(uc,a,n=4):return int.from_bytes(uc.mem_read(a,n),'little')
    def monitor(self,*a):
        def sample(uc,pc,size,_):
            sink=uc.reg_read(UC_ARM_REG_R0)
            plan=read(uc,sink)
            cols=read(uc,sym['maps869'])|read(uc,sym['nes_changes1278'])
            cols=cols//(cols&-cols) if cols else 0
            writer.writerow([read(uc,sink+16)+904,uc.reg_read(UC_ARM_REG_R2),uc.reg_read(UC_ARM_REG_R3),
                             cols,read(uc,plan+26,1),read(uc,plan+20,2),read(uc,sink+33,1)])
        addr=sym['prefix1295']
        self.uc.hook_add(UC_HOOK_CODE,sample,begin=addr,end=addr)
        return orig(self,*a)
    run_case=rt.test.run
    def single(folder,arm,mode,lead,*args,**kw):
        if lead==24:return run_case(folder,src,mode,lead,*args,**kw)
    out.mkdir(parents=True)
    with (out/'mask.csv').open('w',newline='') as fp, patch.object(rt.Clocked,'monitor',monitor), patch.object(rt.test,'run',single):
        writer=csv.writer(fp)
        run.main(name,'release','stage')

if __name__=='__main__':
    import sys
    main(sys.argv[1])
