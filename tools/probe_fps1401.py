# SPDX-License-Identifier: MIT
"""Exercise the real two independent peak slots on the linked Thumb image."""
from session_fps1368 import (Session,Machine,palette,fields,blocks,core,REGS,
    RETURN,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_XPSR,UC_ARM_REG_PC,decode)
from run_nes_input_arm1192 import crc
from prepare_fps1401 import OUT
import sys,json

class Probe(Session):
    def transfer(self,u,pc,size,user):
        op=u.mem_read(u.reg_read(REGS[1]),1)[0]
        addr=u.reg_read(REGS[2])
        super().transfer(u,pc,size,user)
        if op==210 and self.index<=3:
            data=bytearray(u.mem_read(addr,8))
            code=(127,29,70,63,0)[self.cursor-1]
            data[5]|=(self.cursor|(((self.cursor-1)%4)<<5),code,37)[self.index-1]<<1
            data[7]=crc(data[1:7],8)
            u.mem_write(addr,bytes(data))

def test(root,follow=False):
    layout=Machine(root/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014010)).layout
    t=Probe(root,'debug',layout)
    parts=fields('kuro',OUT=core,edition=1348)
    t.test_windows=True
    t.times=[1200,1201,1202,2500,2501] if follow else [99,3110,5525,5701,5999]
    t.mid_poll=True
    t.restart([blocks(parts,generation=i) for i in range(1,6)])
    u=t.uc
    for reg,val in [(REGS[0],0x23602799),(REGS[1],0x23602799),(UC_ARM_REG_SP,t.symbols['__stack']-512),
                    (UC_ARM_REG_LR,RETURN|1),(UC_ARM_REG_XPSR,1<<24)]:
        u.reg_write(reg,val)
    entry=next(v for k,v in t.symbols.items() if k.startswith('native_frames222'))
    u.emu_start(entry|1,RETURN+2,count=40000000)
    assert u.reg_read(UC_ARM_REG_PC)==RETURN and len(t.stamps)==5 and t.calls.count(0xea)==5
    peaks=decode(u.mem_read(t.symbols['ptrcache'],7616),board=0xa0)['peaks']
    print([(p['slot'],p['frame'],p['generation']) for p in peaks])
    rows={p['slot']:p for p in peaks}
    if follow:
        for slot in (6,7):
            assert rows[slot]['successor_of_slot']==slot-5
            assert rows[slot]['frame']==rows[slot-5]['frame']+1==rows[slot]['generation']
        (root/'follow.json').write_text(json.dumps(rows,indent=2))
        return
    for slot,generation,code in [(8,2,29),(9,3,70)]:
        r=rows[slot]
        assert r['frame']==r['generation']==generation
        p=r['input_probe']
        assert p['fpga_ticks']['release_to_capture']==code and p['fpga_ticks']['capture_to_offer']==37
        lo,hi=p['fpga_bounds_ms']['release_to_capture']
        assert (0<lo<hi if slot==8 else lo<hi<0) and p['discard']==('chr_conflict' if slot==8 else 'geometry')
        print(slot,generation,lo,hi)
    (root/'focus.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':
    test(OUT/sys.argv[1])
    test(OUT/sys.argv[1],True)
