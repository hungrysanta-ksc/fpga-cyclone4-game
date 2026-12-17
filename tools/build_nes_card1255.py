# SPDX-License-Identifier: MIT
"""Reserve the entire palette, OAM, HDMA and reveal tail before starting it."""
import sys
from pathlib import Path
from bridge_nes_resume1247 import decode,pack
from build_nes_pace1254 import BASE,stage as prior,verifier,cart,contents,build

def protect(image):
    rom=bytearray(image)
    s=decode(rom)
    assert len(s)==6836
    # Bytes left in the previous DMA budget cannot predict current beam
    # phase after refresh, OAM and list setup. Always sample the beam.
    assert s[0xc45:0xc50]==bytes.fromhex("ad5612c92006b00820af2d")
    s[0xc45:0xc4d]=bytes.fromhex("8006eaeaeaeaeaea")
    # The observed tail uses up to eleven lines from the beam check.
    # Line 236 and later take the existing STOP-aware VBlank wait.
    assert s[0xddb:0xde3]==bytes.fromhex("c9e19014c9f7b010")
    s[0xde0]=236
    packed=pack(s)
    end=0x80e6+len(packed)
    assert end<=0x93c0
    for at in (0xbe,0xd2):
        assert rom[at:at+2]==bytes.fromhex("a693")
        rom[at:at+2]=end.to_bytes(2,'little')
    rom[0xe6:0x13c0]=packed.ljust(0x13c0-0xe6,b'\xff')
    at=BASE-0x8000
    code=verifier(end)
    assert rom[at:at+len(code)]==verifier(0x93a6)
    rom[at:at+len(code)]=code
    assert decode(rom)==s
    return rom

def stage(b):
    prior(b)
    image=protect(cart(contents(b)))
    raw=image[:0x13c0]+image[0x7fc0:]+image[0x1400:0x1c00]+image[0x2000:0x2800]
    (b/"sink-program.hex").write_bytes("".join(raw[i::1024][::-1].hex()+"\n" for i in range(1024)).encode())
    assert cart(contents(b))==image

if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
