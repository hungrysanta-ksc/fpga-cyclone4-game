# SPDX-License-Identifier: MIT
"""Inject status faults into the actual M4B driver at the DMA and timer boundaries."""
import sys,json
from run_nes_joint1279 import ROOT
from run_nes_joint1277 import Observe,v
from unicorn import UC_HOOK_MEM_READ

class Guard(Observe):
    def __init__(self,elf,case):
        super().__init__(elf)
        self.case=case
        self.n=20
        self.armed=False
        self.polls=0
        self.waits=[]
        self.done=[]
        self.uc.hook_add(UC_HOOK_MEM_READ,self.status_read,begin=0x40013008,end=0x4001300b)
    def timer(self,uc,kind,addr,size,val,user):
        if self.case==f'timer{len(self.waits)}':
            # A real elapsed-tick timeout, not a forced false driver return.
            self.uc.mem_write(self.symbols['ticks'],(100).to_bytes(4,'little'))
            return
        super().timer(uc,kind,addr,size,val,user)
    def write(self,uc,kind,addr,size,val,user):
        super().write(uc,kind,addr,size,val,user)
        if addr==0x40000000:
            if val==21:self.waits.append(self.insns*3)
            if val==0:self.done.append(self.insns*3)
        if addr==0x40013004:
            self.armed=val==3
            if self.armed and self.case=='dma':v.write(self,0x40026400,0x08000028)
    def status_read(self,uc,kind,addr,size,value,user):
        if not self.armed:return
        self.polls+=1
        if self.polls>=2:
            busy=self.case=='busy' or (self.case=='delay' and self.polls<6)
            sr=130 if busy else 66 if self.case=='overrun' else 0 if self.case=='txe' else 2
            v.write(self,addr,sr)

def run(elf,case):
    c=Guard(elf,case)
    c.uc.mem_write(c.symbols['nes_board_id'],bytes([0x95]))
    assert c.call('nes_cf86_check094',[])
    c.uc.mem_write(0x2001a000,bytes([224])+bytes(19))
    ok=c.call('native_transfer165',[0,0x2001a000,0x2001b000,c.n])
    assert bool(ok)==(case in ('clean','delay')),(case,ok,c.polls,c.stamps)
    assert bool(c.call('nes_cf86_failed094',[]))==bool(not ok)
    assert [s[0] for s in c.stamps][-1]==16
    assert not v.word(c,0x40013004) and not (v.word(c,0x40013000)&64)
    assert not ((v.word(c,0x40026410)|v.word(c,0x40026458))&1)
    assert len(c.waits)==len(c.done) and not v.word(c,0x40000000)
    if ok:
        assert len(c.waits)==4 and all(b-a>=168 for a,b in zip(c.waits,c.done))
        assert [k for k,t in c.stamps]==[16,1<<20,3,16]
        if case=='delay':assert c.polls>=6
    if case in ('timer1','timer2'):assert not c.polls
    return dict(success=bool(ok),sr_reads=c.polls,timers=len(c.waits))

def main(work,trial):
    work.mkdir()
    result={}
    for mode in ('release','debug'):
        elf=ROOT/trial/mode/'link/src/obj-nes-100/sd2snes.elf'
        result[mode]={}
        for case in ('clean','delay','dma','overrun','busy','txe','timer1','timer2','timer3','timer4'):
            result[mode][case]=run(elf,case)
            print(mode,case,result[mode][case],flush=True)
    (work/'driver.json').write_text(json.dumps(result,indent=2))

if __name__=='__main__':main(ROOT/sys.argv[1],sys.argv[2])
