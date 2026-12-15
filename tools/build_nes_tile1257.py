# SPDX-License-Identifier: MIT
"""Drain accepted tiles before a later map while there is room for 2048 bytes."""
from pathlib import Path
import sys
from build_nes_tail1256 import BASE,stage as prior,verifier,cart,contents,build,decode,pack

def optimize(image,trial='head'):
    rom=bytearray(image)
    s=decode(rom)
    assert len(s)==6836
    # Take an accepted head tile before looking for a later map.
    # The late-beam fallback at $36c8 may still choose a shorter map.
    assert s[0xe29:0xe2d].hex()=="b003a880"
    assert trial in ("sole","later","head")
    if trial=="head":
        s[0xe29:0xe2b]=bytes.fromhex("b02b")
    else:
        assert s[0xe42:0xe47].hex()=="ec5212f01b"
        s[0xe42:0xe47]=bytes.fromhex("8003eaeaea")
    # At 243 a full 2048-byte DMA still has 18 lines after the latch.
    # Preserve the separate map and late short-tile rules.
    assert s[0xea0:0xea4].hex()=="c9e99011"
    if trial!='sole':s[0xea1]=244
    packed=pack(s)
    end=0x80e6+len(packed)
    assert end<=0x93c0,hex(end)
    for at in (0xbe,0xd2):
        assert rom[at:at+2]==bytes.fromhex("aa93")
        rom[at:at+2]=end.to_bytes(2,"little")
    rom[0xe6:0x13c0]=packed.ljust(0x13c0-0xe6,b'\xff')
    at=BASE-0x8000
    code=verifier(end)
    assert rom[at:at+len(code)]==verifier(0x93aa)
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
