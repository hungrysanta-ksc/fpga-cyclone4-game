# SPDX-License-Identifier: MIT
"""Check every basis bit of the folded update and non-fixture CMD17 sectors."""
import random,json,sys
from pathlib import Path
from pins_nes_card1255 import Pins,lanes,lab

def basis():
    # This update is linear in 64 register bits and 16 input bits.
    for i in range(80):
        state,word=divmod(1<<i,65536)
        hi,lo=divmod(state,1<<32)
        f=(hi>>16)^word
        hi=((hi<<16)^(lo>>16)^(f<<16)^(f>>12))&0xffffffff
        lo=((lo<<16)^(f<<20)^f)&0xffffffff
        for j in (12,8,4,0):
            v=(state>>60)^((word>>j)&15)
            state=((state<<4)&0xffffffffffffffff)^(v<<48)^(v<<20)^v
        assert (hi<<32)|lo==state
    return 80

def run(root):
    lab.STACK=0x2000fd00
    rng=random.Random(1255)
    pages=[bytes(512),b"\xff"*512,bytes(range(256))*2]+[rng.randbytes(512) for _ in range(9)]
    result=dict(basis=basis(),pages=[])
    for i,data in enumerate(pages):
        p=Pins(66,0,elf=root/"link01/candidate/image.elf")
        p.page=data
        p.bits=lanes(data)
        result["pages"].append(p.check()["total"])
    print(result)
    (root/"vectors.json").write_text(json.dumps(result))

if __name__=="__main__":run(Path(sys.argv[1]))
