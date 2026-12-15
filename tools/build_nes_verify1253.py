# SPDX-License-Identifier: MIT
"""Warm STOP entry only. Leave reset, copy and post-copy ROM verifier intact."""
import sys
from pathlib import Path
from build_nes_handoff1248 import stage as prior, build, cart, contents
from measure_nes_port1165 import Code

BASE=0x9a62

def verifier(end):
    c=Code(BASE)
    e,m,b=c.emit,c.absolute,c.branch
    def available():
        m(0xe0,end); b(0xb0,"bad")  # CPX before every compressed byte
    def get():
        c.long(0xbf,0); e(0xe8)     # LDA.l ROM,X / INX preserves flag carry
    def pair():
        m(0xbd,0); m(0xd9,0); b(0xd0,"bad")
        e(0xe8,0xc8)
    m(0xa2,0x80e6); m(0xa0,0x2000); e(0x64,3)
    c.label("next")
    m(0xc0,0x3ab4); b(0xf0,"done")  # literals advance by one, matches bounded below
    available()
    e(0x46,3); b(0xd0,"token")
    get(); available()
    e(0x38,0x6a,0x85,3)             # SEC / ROR / STA flags
    c.label("token")
    get(); b(0xb0,"match")
    m(0xd9,0); b(0xd0,"bad"); e(0xc8); b(0x80,"next")
    c.label("done")
    m(0x4c,0x80bd)                  # exact X end, ASL mode, dispatch
    c.label("bad")
    m(0x4c,0x8000)                  # reset SP and widths even inside PHX
    c.label("match")
    e(0x48,0x4a,0x4a,0x4a,0x4a,0x85,5,0x68,0x29,15)
    b(0xf0,"short")
    e(0x1a,0x1a,0x85,6)
    available(); get(); e(0x85,4); b(0x80,"bounds")
    c.label("short")
    e(0xa5,5,0x85,4,0x64,5,0xa9,2,0x85,6)
    c.label("bounds")
    e(0xc2,0x20,0x98,0x18,0x65,6)
    m(0xc9,0x3ab5); b(0xb0,"bad")
    e(0x98,0xe5,4)                  # C clear, source = Y - distance - 1
    m(0xc9,0x2000); b(0x90,"bad")
    e(0xda,0xaa,0xa5,6,0x4a,0x85,6)
    b(0x90,"pairs")
    # Odd lengths >=3 overlap the first pair by one. The earlier source
    # establishes every following byte, including distance-one matches.
    pair()
    c.label("pairs")
    pair(); e(0xe8,0xc8,0xc6,6); b(0xd0,"pairs")
    e(0xfa,0xe2,0x20)
    c.jump("next")
    return c.finish()

def optimize(image):
    rom=bytearray(image)
    assert rom[0xbe:0xc0]==rom[0xd2:0xd4]==bytes.fromhex("a693")
    assert rom[0x1b26:0x1b2d]==bytes.fromhex("a98085024c2880")
    code=verifier(0x93a6)
    assert len(code)<=0x9b00-BASE and set(rom[BASE-0x8000:0x1b00])=={255}
    rom[BASE-0x8000:BASE-0x8000+len(code)]=code
    rom[0x1b2a:0x1b2f]=bytes([0x64,7,0x4c])+BASE.to_bytes(2,"little")
    return rom

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
