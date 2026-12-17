# SPDX-License-Identifier: MIT
"""Keep the beam gate, specialize the fixed two-descriptor final upload."""
from pathlib import Path
import sys
from measure_nes_port1165 import Code
from build_nes_card1255 import BASE,stage as prior,verifier,cart,contents,build,decode,pack

def raw():
    c=Code(0x323a)
    e,m,b=c.emit,c.absolute,c.branch
    # $3410 produces at most six mask bits. $1240 is in 1..7 here.
    # DMA increments the source by 64, while VMAIN=$81 walks a column.
    m(0xa2,64)
    e(0xa4,0x76,0xe2,0x20,0xa9,3,0x85,0x66)
    c.label("row")
    m(0xad,0x1240);e(0x85,0x68)
    c.label("column")
    m(0xad,0x6001);b(0x30,"abort")
    e(0x46,0x78);b(0x90,"send")
    e(0xc2,0x20);m(0xad,0x4302);e(0x18);m(0x69,64);m(0x8d,0x4302)
    e(0xe2,0x20);b(0x80,"advance")
    c.label("send")
    m(0x8c,0x2116);m(0x8e,0x4305);e(0xa9,1);m(0x8d,0x420b)
    c.label("advance")
    e(0xc8,0xc6,0x68);b(0xd0,"column")
    e(0xc2,0x20,0xa5,0x76,0x18);m(0x69,8);e(0x85,0x76,0xa8,0xe2,0x20,0xc6,0x66)
    b(0xd0,"row")
    m(0xad,0x125c);e(0xc9,1);b(0xf0,"done")
    # Restore the fixed $ff source and write only the low bytes.
    m(0xa2,0x1808);m(0x8e,0x4300);m(0xa2,0x9bff);m(0x8e,0x4302)
    m(0x9c,0x4304);e(0xa9,1);m(0x8d,0x2115)
    m(0xa2,32);m(0xad,0x1240);e(0x85,0x68)
    c.label("clear")
    m(0xad,0x6001);b(0x30,"abort")
    m(0x8c,0x2116);m(0x8e,0x4305);e(0xa9,1);m(0x8d,0x420b)
    e(0xc8,0xc6,0x68);b(0xd0,"clear")
    c.label("done")
    m(0x4c,0x32d0)
    c.label("abort")
    e(0xa9,1);m(0x8d,0x1236);e(0xc2,0x20);m(0x20,0x3609);m(0x4c,0x33be)
    return c.finish()

def tail():
    c=Code(0x2c5c)
    e,m,b=c.emit,c.absolute,c.branch
    # Only caller $2c29 sets count=2. $2ac1 constructs palette then OAM.
    # Validate both types before either DMA, retain both source/length pairs.
    e(0xc2,0x20)
    for addr,value in ((0x1026,2),(0x1106,1),(0x110e,2)):
        m(0xad,addr);m(0xc9,value);b(0xd0,"abort")
    m(0xa2,0x2202);m(0x8e,0x4300)
    m(0xac,0x1100);m(0x8c,0x4302)
    m(0xae,0x1104);m(0x8e,0x4305)
    e(0xe2,0x20);m(0x9c,0x2121);e(0xa9,0x7f);m(0x8d,0x4304)
    e(0xa9,1);m(0x8d,0x420b)
    m(0xa2,0x0400);m(0x8e,0x4300)
    m(0xac,0x1108);m(0x8c,0x4302)
    m(0xae,0x110c);m(0x8e,0x4305)
    m(0x9c,0x2102);m(0x9c,0x2103);m(0x8d,0x420b)
    m(0x4c,0x2ce4)
    c.label("abort")
    m(0x4c,0x2d36)
    return c.finish()

def optimize(image,*,control=False):
    rom=bytearray(image)
    s=decode(rom)
    def put(a,z,data):
        assert len(data)<=z-a,(hex(a),len(data),z-a)
        s[a-8192:z-8192]=data.ljust(z-a,b'\xea')
    assert s[0xc5c:0xc62].hex()=="c220ad26100a" and s[0xce4:0xce6].hex()=="c220"
    assert s[0x123a:0x123f].hex()=="a903008566" and s[0x12d0:0x12d4].hex()=="e220a980"
    assert s[0xdb1:0xdb6].hex()=="ad2410f03d"
    # The earlier display need not be enabled for a valid beam sample.
    # Keep VBlank, latch status, high bit, range and STOP guards.
    put(0x2db1,0x2db6,bytes.fromhex("8003"))
    if control:
        # Rejected timing control. Allow line 236 and avoid polling the
        # gamepad twice within VBlank. Never used in the board build.
        assert s[0xddf:0xde3].hex()=="c9ecb010"
        s[0xde0]=237
        assert s[0xc2f:0xc39].hex()=="e220ad2510c902f0034c"
        put(0x2c2f,0x2c4d,bytes.fromhex(
            "e220 ad0160 300a ad1242 1005 9c3812 800a c220 201936 f003 4c392d c220"))
    put(0x2c5c,0x2ce4,tail())
    put(0x323a,0x32d0,raw())
    packed=pack(s)
    end=0x80e6+len(packed)
    assert end<=0x93c0,hex(end)
    for at in (0xbe,0xd2):
        assert rom[at:at+2]==bytes.fromhex("a493")
        rom[at:at+2]=end.to_bytes(2,"little")
    rom[0xe6:0x13c0]=packed.ljust(0x13c0-0xe6,b'\xff')
    at=BASE-0x8000
    code=verifier(end)
    assert rom[at:at+len(code)]==verifier(0x93a4)
    rom[at:at+len(code)]=code
    assert decode(rom)==s
    return rom

def stage(b):
    prior(b)
    image=optimize(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
