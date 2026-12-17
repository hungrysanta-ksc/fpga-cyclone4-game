# SPDX-License-Identifier: MIT
"""Bound each complete LZ flag group once and pace the first idle queue."""
from pathlib import Path
import sys
from build_nes_verify1253 import BASE, Code, verifier as original, stage as prior, build, cart, contents
from bridge_nes_resume1247 import ENTRY

IDLE=0x9bda

def verifier(end):
    c=Code(BASE)
    e,m,b=c.emit,c.absolute,c.branch
    def get():
        c.long(0xbf,0); e(0xe8)            # preserve token carry
    def pair():
        m(0xbd,0); m(0xd9,0); b(0xd0,"bad")
        e(0xe8,0xc8)
    m(0xa2,0x80e6); m(0xa0,0x2000); e(0x64,3)
    c.label("next")
    e(0x46,3); b(0xd0,"token")
    # With flags exhausted, X points at the next control byte and $03=0.
    # Reserve 1+8*2 bytes of ROM and 8*17 bytes of output, even for a
    # malformed group. Near either limit use the original exact decoder.
    m(0xe0,end-16); b(0xb0,"tail")
    m(0xc0,0x3ab4-8*17+1); b(0xb0,"tail")
    get()
    e(0x38,0x6a,0x85,3)
    c.label("token")
    get(); b(0xb0,"match")
    m(0xd9,0); b(0xd0,"bad"); e(0xc8); b(0x80,"next")
    c.label("tail")
    m(0x4c,0x8030)                         # exact stream end + final dispatch
    c.label("bad")
    m(0x4c,0x8000)
    c.label("match")
    e(0x48,0x4a,0x4a,0x4a,0x4a,0x85,5,0x68,0x29,15)
    b(0xf0,"short")
    e(0x1a,0x1a,0x85,6)
    get(); e(0x85,4); b(0x80,"source")
    c.label("short")
    e(0xa5,5,0x85,4,0x64,5,0xa9,2,0x85,6)
    c.label("source")
    # Back-reference source is checked per token, including overlap.
    e(0xc2,0x20,0x98,0x18,0xe5,4)
    m(0xc9,0x2000); b(0x90,"bad")
    e(0xda,0xaa,0x46,6)
    b(0x90,"pairs")
    pair()
    c.label("pairs")
    pair(); e(0xe8,0xc8,0xc6,6); b(0xd0,"pairs")
    e(0xfa,0xe2,0x20)
    c.jump("next")
    return c.finish()

def idle():
    c=Code(IDLE)
    e,m,b=c.emit,c.absolute,c.branch
    e(0x29,1); b(0xd0,"return")            # retain original packet status
    m(0xad,0x1228); m(0x0d,0x1248)        # active frame or committed bank
    b(0xd0,"empty")
    # One additional STOP check in the middle of a bounded pause. No
    # status reads inside the countdown and no writes to the packet port.
    e(0xda); m(0xa2,32)
    c.label("wait")
    e(0xca); b(0xd0,"wait")
    m(0xad,0x6001); b(0x30,"stop")
    m(0xa2,32)
    c.label("wait2")
    e(0xca); b(0xd0,"wait2")
    c.label("stop")
    e(0xfa)
    c.label("empty")
    e(0xa9,0)
    c.label("return")
    e(0x6b)
    return c.finish()

def optimize(image):
    rom=bytearray(image)
    old=original(0x93a6)
    start=BASE-0x8000
    assert rom[start:start+len(old)]==old and rom[0x30:0x33]==bytes.fromhex("c0b43a")
    assert rom[0x1b26:0x1b2f]==bytes.fromhex("a980850264074c629a")
    code=verifier(0x93a6)
    assert len(code)<=len(old)
    rom[start:start+len(old)]=code.ljust(len(old),b"\xff")
    at=ENTRY-0x8000+30
    assert rom[at:at+6]==bytes.fromhex("ad006029016b")
    rom[at+3:at+6]=bytes([0x4c,IDLE&255,IDLE>>8])
    data=idle()
    assert len(data)<=0x9c00-IDLE and set(rom[IDLE-0x8000:0x1c00])=={255}
    rom[IDLE-0x8000:IDLE-0x8000+len(data)]=data
    return rom

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
