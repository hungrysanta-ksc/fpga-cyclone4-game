# SPDX-License-Identifier: MIT
"""Observe SPI1 dividers at the actual linked DMA-enable instruction."""
from run_nes_joint1277 import Observe,v
from prepare_fps1463 import routes
from spi_fps1463 import BASE,OUT,ARM
import json,sys

FAST={0xd0:8,0xd1:255,0xd2:8,0xd3:8,0xe0:20,0xe1:259,0xe8:20,0xe9:105,0xea:7}
CTRL={0xcf:8,0xd4:8,0xdf:8,0xe2:8,0xe7:8,0xeb:7,0x70:8,0x73:8,0x60:8,0x65:8}
def rate(c,chip,op,n):
    c.stamps=[]
    c.n=n
    c.hz=None
    c.uc.mem_write(c.symbols['nes_board_id'],bytes([chip]))
    assert c.call('nes_cf86_check094',[])
    c.uc.mem_write(0x2001a000,bytes([op])+bytes(n-1))
    assert c.call('native_transfer165',[0,0x2001a000,0x2001b000,n])
    assert [k for k,t in c.stamps]==[16,1<<20,3,16]
    assert v.word(c,0x40020400)==0x440 and not v.word(c,0x40013004) and not v.word(c,0x40013000)
    return c.hz

def test(label):
    root,mode=label.split('/')
    src=(BASE/'trial' if root=='base' else OUT/root)/mode/'link/src'
    ids=routes(src)
    c=Observe(src/'obj-nes-100/sd2snes.elf')
    fast=set()
    count=0
    for chip in range(256):
        table=FAST|CTRL if chip in ids else {0xd0:8}
        results={op:rate(c,chip,op,n) for op,n in table.items()}
        count+=len(results)
        if root=='base' and results[0xd0]==5250000:fast.add(chip)
        if root!='base' and chip in ids and (root!='control' or chip!=0x87):fast.add(chip)
        for op,hz in results.items():
            assert hz==(5250000 if chip in fast and op in FAST else 2625000),(label,chip,op,hz)
    assert fast<=ids.keys()
    active=sorted({ids[i] for i in fast})
    result=dict(profile=label,commands=count,boards=active,fast={f'{k:02x}':ids[k] for k in sorted(fast)})
    (OUT/('rates-'+root+'-'+mode+'.json')).write_text(json.dumps(result))
    print(label,count,len(active),len(fast),flush=True)

if __name__=='__main__':
    for label in sys.argv[1:]:test(label)
