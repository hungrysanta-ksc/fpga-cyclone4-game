# SPDX-License-Identifier: MIT
"""Bound idle and in-flight E1 independently. Keep $6003 and all ACK checks."""
from build_nes_status1261 import stage as prior,build,cart,contents,Code,STATUS,Path,sys
from build_nes_wait1260 import pack,decode

FAST=0x9bce
IDLE=FAST+14

def idle_code(edge=True):
    c=Code(FAST)
    e,m,b=c.emit,c.absolute,c.branch
    # Count 24 more samples only if the first busy sample arrived.
    # A stuck SS expires as $80, masked to zero by the existing epilogue.
    c.label("busy")
    m(0xa0,24)
    c.label("fast")
    m(0xad,0x6003);b(0x10,"restore")
    e(0x88);b(0xd0,"fast")
    c.label("restore")
    m(0x4c,STATUS)
    assert len(c.data)==IDLE-FAST
    # Preserve the old ready branch. Cold check is in the font padding.
    b(0xd0,"done");m(0x20,0x9a36);b(0xd0,"empty")
    e(0xda,0x5a);m(0xa0,32)
    if edge:b(0x80,"sample")
    c.label("again")
    m(0xa2,44 if edge else 40)
    c.label("delay")
    e(0xca);b(0xd0,"delay")
    c.label("sample")
    m(0xad,0x6003);b(0x30,"busy");b(0xd0,"restore")
    # Do not count down another 40 iterations after the final idle sample.
    e(0x88);b(0xd0,"again");b(0x80,"restore")
    c.label("empty")
    e(0xa9,0)
    c.label("done")
    e(0x6b)
    return c.finish()

def poll(image,edge=False):
    rom=bytearray(image)
    # LDA long already sets Z on the full 16-bit word. Keep all eight
    # reads in order. Reclaim four immediate zero compares.
    c=Code(0x9b60)
    m,e,b=c.absolute,c.emit,c.branch
    e(0xa5,2);b(0xf0,"legacy")
    m(0xad,0x6001);b(0x30,"legacy")
    m(0xad,0x6000);b(0xf0,"legacy")
    e(0xc2,0x20);m(0xad,0x6004);m(0xc9,37);b(0xd0,"bad")
    for i,v in enumerate((0x502,0,2,0,2,0,21,0)):
        c.long(0xaf,0x400000+2*i)
        if v:m(0xc9,v)
        b(0xd0,"bad")
    e(0xe2,0x20);c.long(0xaf,0x41040c);e(0x29,0xcc,0xc9,0x40);b(0xd0,"legacy")
    m(0xad,0x6001);b(0x30,"legacy")
    m(0x4c,0xa000)
    c.label("bad");e(0xe2,0x20)
    c.label("legacy");c.long(0x5c,0x7e2000)
    header=c.finish()
    assert len(header)==FAST-0x9b60 and rom[0x1bd6:0x1bda].hex()=="5c00207e"
    assert rom[0x1a36:0x1a3d]==b"\xff"*7 and rom[0x2704:0x2707].hex()=="4cda9b"
    rom[0x1a36:0x1a3d]=bytes.fromhex("ad28120d481260")
    rom[0x2705:0x2707]=IDLE.to_bytes(2,"little")
    data=header+idle_code(edge)
    assert len(data)<=0x9bff-0x9b60 and rom[0x1bff]==255
    rom[0x1b60:0x1bff]=data.ljust(0x9bff-0x9b60,b"\xff")
    return rom

def receiver(s):
    s=bytearray(s)
    # The only entry to $2c2f immediately follows $1025=2. Keep the
    # state check and sticky STOP, but service the pad in $2daf only.
    # Each beam outcome already calls $3619 before allowing final DMA.
    old=bytes.fromhex("e220ad2510c902f0034c362dc220201936f0034c392d8006eaeaeaeaeaea")
    assert s[0xc2f:0xc4d]==old and s[0xc4d:0xc50].hex()=="20af2d"
    assert s[0xc20:0xc2f].hex()=="e220a9028d2510c220202f2cc22060"
    # Tail-call the same finalizer, retaining the REP #$20 on both exits.
    # A is still $0002 after STA $1026.
    assert s[0xc1a:0xc20].hex()=="a902008d2610"
    c=Code(0x2c20)
    m,e,b=c.absolute,c.emit,c.branch
    c.labels["beam"]=0x2c4d
    e(0xe2,0x20);m(0x8d,0x1025);m(0xad,0x1025);e(0xc9,2);b(0xf0,"stop")
    m(0x4c,0x2d36)
    c.label("stop")
    m(0xad,0x6001);b(0x30,"abort")
    m(0xad,0x1236);b(0xf0,"beam")
    c.label("abort")
    e(0xa9,1);m(0x8d,0x1236);e(0xc2,0x20);m(0x20,0x3609);m(0x4c,0x2d39)
    assert len(c.data)<=0x2d
    s[0xc20:0xc4d]=c.finish().ljust(0x2d,b"\xea")
    # $2d36 just returns. STOP must also write $e4 at $2d39.
    assert s[0xd39:0xd40].hex()=="e220a9e48d2510"
    return s

def optimize(image):
    rom=poll(image,True)
    s=receiver(decode(rom))
    payload=pack(s,0x93c0-0x80e6)
    assert len(payload)==0x93c0-0x80e6
    rom[0xe6:0x13c0]=payload
    assert decode(rom)==s
    return rom

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":raise SystemExit(build(Path(sys.argv[1]),stage))
