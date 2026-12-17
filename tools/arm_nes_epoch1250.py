# SPDX-License-Identifier: MIT
"""Build full E1 proofs for two distinct recovery epochs, resetting generation."""
from pathlib import Path
import test_nes_runtime1246 as lab
from test_nes_runtime1246 import P,Live,D1,emit
import sys,json
W=P/"nes-window1250"
ELF=P/"nes-window1249/link02/candidate/image.elf"

def blocks(g,gen):
    source=[bytes.fromhex(b) for k,i,b in map(str.split,D1.read_text().splitlines()) if int(k)==g]
    assert len(source)==17
    for i,b in enumerate(source):
        p=0
        while p<len(b):
            assert int.from_bytes(b[p+2:p+4],"big")==g-904,(i,p,b.hex())
            b=b[:p+2]+gen.to_bytes(2,"big")+b[p+4:]
            p+=len(b)-p if b[p:p+2]==b"\xff\xff" else (12,5,11,9,11,5,6,12)[b[p]>>5]
        assert p==len(b)
        yield b

def run(out,first,inputs=blocks):
    a=Live(ELF)
    old=lab.response
    def checked(flags,*args):
        # End after the second checked SEAL without letting ARM issue
        # any scroll before the CPU has switched. Supply the real STOP.
        if args and a.ack[:2]==b"\x01\x03" and a.ack[8:10]==b"\x02\x00":
            if checked.seen:
                a.statuses=[16,32,32,48,0]
                return old(16)
            checked.seen=True
        return old(flags,*args)
    checked.seen=False
    lab.response=checked
    pages=bytearray()
    try:
        assert a.boot()
        for gen in (1,2):
            a.gen=904+gen
            a.index=0;a.prepared=False;a.retired=True
            a.blocks=list(inputs(first+gen-1,gen))
            for _ in range(len(a.blocks)+6):
                ok=a.invoke("nes_runtime165_step",a.ctx)
                assert ok,(a.gen,a.i,a.index,bytes(a.uc.mem_read(a.ctx+1400,12)).hex())
                if a.index==len(a.blocks):break
            assert a.index==len(a.blocks) and a.writes[-1][0]==3
            for p in a.writes:
                if p[:2]==b"\x02\x02" and p[8]==gen:
                    assert int.from_bytes(p[10:12],"little")==len(pages)%4096
                    pages.extend(p[16:])
            assert len(pages)==4096*gen
        assert checked.seen
        out.mkdir()
        emit(out,a)
        (out/"page.hex").write_text(pages.hex(" "))
        print(first,a.i,a.token,len(pages))
    finally:lab.response=old
    return pages

if __name__=="__main__":
    out=W/sys.argv[1]
    out.mkdir()
    pages=b"".join(run(out/str(g),g) for g in (970,972))
    assert len(set(pages[i:i+4096] for i in range(0,len(pages),4096)))>=2
    (out/"proof.hex").write_text(pages.hex(" "))
