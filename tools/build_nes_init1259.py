# SPDX-License-Identifier: MIT
"""Reuse the forced-blank fixed zero source for both VRAM tilemap tails."""
from build_nes_tile1257 import stage as prior,build,cart,contents,decode,pack,sys,Path
from build_nes_pace1254 import BASE,Code,verifier as old

def verifier(end):
    # The low bit at $03 is either a match or the sentinel. When it is
    # zero, two literal bytes are available in this bounded group.
    c=Code(BASE)
    e,m,b=c.emit,c.absolute,c.branch
    def get():
        c.long(0xbf,0);e(0xe8)
    def pair():
        m(0xbd,0);m(0xd9,0);b(0xd0,"bad")
        e(0xe8,0xc8)
    m(0xa2,0x80e6);m(0xa0,0x2000);e(0x64,3)
    c.label("next")
    e(0x46,3);b(0xd0,"token")
    m(0xe0,end-16);b(0xb0,"tail")
    m(0xc0,0x3ab4-8*17+1);b(0xb0,"tail")
    get();e(0x38,0x6a,0x85,3)
    c.label("token")
    b(0xb0,"match")
    e(0x46,3);b(0xb0,"single")
    e(0xc2,0x20);get();m(0xd9,0);b(0xd0,"bad")
    e(0xe8,0xc8,0xc8,0xe2,0x20);b(0x80,"next")
    c.label("tail")
    m(0x4c,0x8030)
    c.label("bad")
    m(0x4c,0x8000)
    c.label("single")
    # CMP sets zero after a successful literal, so recheck $03 before
    # dispatching the already-consumed match bit.
    get();m(0xd9,0);b(0xd0,"bad");e(0xc8,0xa5,3);b(0xf0,"next")
    c.label("match")
    get()
    e(0x48,0x4a,0x4a,0x4a,0x4a,0x85,5,0x68,0x29,15)
    b(0xf0,"short")
    e(0x1a,0x1a,0x85,6)
    get();e(0x85,4)
    c.labels["short"]=0x9b2f
    c.label("source")
    e(0xc2,0x20,0x98,0x18,0xe5,4)
    m(0xc9,0x2000);b(0x90,"bad")
    e(0xda,0xaa,0x46,6);b(0x90,"pairs")
    pair()
    c.label("pairs")
    pair();e(0xe8,0xc8,0xc6,6);b(0xd0,"pairs")
    e(0xfa,0xe2,0x20)
    c.jump("next")
    short=bytes.fromhex("a50585046405a90285064c")+c.labels["source"].to_bytes(2,"little")
    return c.finish(),short

def optimize(image,mode="edge"):
    if mode=="ref":return image
    rom=bytearray(image)
    s=decode(rom)
    assert s[0x183:0x189].hex()=="20802f207233"
    assert s[0xfa5:0xfb2].hex()=="a90000a2e0038d1821cad0fa60"
    assert rom[0x7fd6]==0 and s[0x1372:0x137e].hex()=="a909188d0043a9d6ff8d0243"
    assert s[0x13ae:0x13bd].hex()=="e220a9018d0b42c220a980808d5a12"
    # $3372 leaves channel zero in fixed mode 1 at $00:ffd6. Both
    # originally cleared regions are disjoint from $7000 and $b000.
    s[0x183:0x189]=bytes.fromhex("20723320802f")
    # $33ae starts channel 0, restores M=16, writes the same $125a flag
    # and returns directly to either the second row setup or the caller.
    s[0xfa5:0xfb1]=bytes.fromhex("a9c0078d05434cae33eaeaea")
    if mode=="edge":
        # Enter the second half of wait169 when $4212 already sampled
        # active video. Do not discard a rising edge during the STOP poll.
        assert s[0x18f3:0x18f6].hex()=="20e239"
        assert s[0x19e2:0x19e7].hex()=="ad1242102a"
        assert s[0xd83:0xd89].hex()=="a9ffff8d3e10"
        check=bytes.fromhex("ad12423006c220684c832d4ce739")
        assert set(s[0xe7c:0xe7c+len(check)])=={0xea}
        s[0x18f3:0x18f6]=bytes.fromhex("207c2e")
        s[0xe7c:0xe7c+len(check)]=check
    packed=pack(s)
    end=0x80e6+len(packed)
    assert end<=0x93c0,hex(end)
    for at in (0xbe,0xd2):
        assert rom[at:at+2].hex()=="ab93"
        rom[at:at+2]=end.to_bytes(2,"little")
    rom[0xe6:0x13c0]=packed.ljust(0x13c0-0xe6,b'\xff')
    pos=BASE-0x8000
    assert rom[pos:pos+136]==old(0x93ab)
    code=old(end)
    if mode!="dma":
        code,short=verifier(end)
        assert len(short)<=17 and set(rom[0x1b2f:0x1b40])=={255}
        rom[0x1b2f:0x1b2f+len(short)]=short
    assert len(code)<=158 and set(rom[pos+136:0x1b00])=={255}
    rom[pos:0x1b00]=code.ljust(158,b'\xff')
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
