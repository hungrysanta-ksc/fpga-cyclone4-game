# SPDX-License-Identifier: MIT
"""Execute the linked logger. Only DWT and the passive SPI read are test doubles."""
import struct
from check_fps1478 import q,fold,patch,sample,OUT
from diag_fps1478 import decode,counters
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0 as R0,UC_ARM_REG_LR as LR,UC_ARM_REG_PC as PC

def check():
    root=OUT/'final'
    r=q.c.Trial(root,'debug',q.c.layout(root,'debug'))
    now=0
    def tick(u,ad,size,unused):
        nonlocal now
        now+=42000
        u.mem_write(0xe0001004,struct.pack('<I',now))
    def spi(u,ad,size,unused):
        u.mem_write(u.reg_read(R0),bytes.fromhex('00 00 8d 00 d2'))
        u.reg_write(R0,1)
        u.reg_write(PC,u.reg_read(LR))
    for name,callback in [('page905',spi),('nes_resident211_commit',tick)]:
        a=r.symbols[name]&~1
        r.uc.hook_add(UC_HOOK_CODE,callback,begin=a,end=a)
    with patch.object(q.c,'picture',fold),patch.object(q.c.video,'upload',q.b.masked):
        q.c.play(r,162,sample('next')[0][:3],False,dirty_pages=[255]*3)
    b=r.uc.mem_read(r.symbols['ptrcache'],7616)
    # Mirror only the RUN shutdown prefix. Capture rows come from linked C.
    struct.pack_into('<8I',b,0,0x3531425a,1478,3,12,1,0,0,3)
    struct.pack_into('<I',b,464,3)
    data=decode(b)
    for item in (data['largest_maps'][0],data['peaks'][0]):
        assert item['receiver']['dma_bytes']==3328 and item['receiver']['port6001']==512
    assert data['largest_maps'][0]['rows']==64
    assert not counters(0,0)['valid'] and not counters(0xdfff8000,0)['valid']
    for offset in (4,464,1571,7040,7467):
        bad=b.copy()
        bad[offset]^=128
        try:decode(bad)
        except ValueError:continue
        raise AssertionError(offset)
    print('PASS linked ARM V47 peak, per-second map, tags, saturation and 5 corruptions')

if __name__=='__main__':check()
