# SPDX-License-Identifier: MIT
"""Measure each opcode's actual SPI divider at DMA enable and replay in the 1276 rendezvous."""
import sys
from run_nes_joint1276 import run, ARM_HZ, OUT, OLD
from driver_nes_handoff1231 import Driver, v
from stage_nes_joint1277 import ROOT

class Observe(Driver):
    def write(self,uc,kind,addr,size,value,user):
        if addr==0x40013004 and value==3:
            cr1=v.word(self,0x40013000)
            assert cr1&64
            self.hz=ARM_HZ>>(1+((cr1>>3)&7))
        super().write(uc,kind,addr,size,value,user)

def probe(elf,op,n,board):
    c=Observe(elf)
    c.n=n
    c.uc.mem_write(c.symbols['nes_board_id'],bytes([board]))
    assert c.call("nes_cf86_check094",[])
    c.uc.mem_write(0x2001a000,bytes([op])+bytes(n-1))
    assert c.call("native_transfer165",[0,0x2001a000,0x2001b000,n])
    assert [k for k,t in c.stamps]==[16,1<<20,3,16]
    _,cs,dma,end=[t for k,t in c.stamps]
    assert v.word(c,0x40020400)==0x440 and not v.word(c,0x40013004) and not v.word(c,0x40013000)
    return cs,dma-cs,end-dma,3*c.insns-end,c.hz

def profile77(elf):
    lengths={208:8,209:131,210:8,211:8,224:20,225:259,232:20,233:105,234:7,235:7}
    cost={op:probe(elf,op,n,0x95) for op,n in lengths.items()}
    assert probe(elf,0xe1,259,0x94)[4]==probe(elf,0x70,8,0x95)[4]==cost[235][4]==2625000
    assert all(cost[op][4]==cost[225][4] for op in lengths if op!=235)
    return cost

if __name__=='__main__':
    trial,mode,suffix=sys.argv[1:4]
    if mode=='guards':
        from check_nes_joint1276 import main
        main(ROOT/suffix,ROOT/trial,profile77,True)
        sys.exit(0)
    assert mode in ('debug','release') and suffix in ('progress','polls','title')
    for lead in (24,6):
        run(ROOT/f'{trial}-{mode}-{suffix}-{lead}',OLD if trial=='old' else OUT/'arm02' if trial=='base' else ROOT/trial,mode,lead,71,
            title=suffix.startswith('title'),driver=profile77,version=1277)
