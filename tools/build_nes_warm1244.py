# SPDX-License-Identifier: MIT
"""A separate warm entry in the unused tail of the existing board menu ROM."""
from pathlib import Path
import sys
from build_nes_segments1244 import stage as prior, build


def warm(data):
    rom=bytearray(data)
    assert len(rom)==0x1c00 and set(rom[0x1b00:0x1b60])=={255}
    assert rom[0x26:0x2b]==bytes.fromhex("64 02 a2 e6 80")
    assert rom[0xc2:0xcb]==bytes.fromhex("06 02 b0 05 c6 02 4c 28 80")
    failure=rom[0xdc:0xe6]
    assert failure==bytes.fromhex("e2 20 a9 e1 8f 00 70 00 80 fe")
    # $02 is 00 for cold copy, FF for mandatory post-copy verification.
    # 80 requests a full verification of existing WRAM using the same decoder.
    entry=rom[:0x26]+bytes.fromhex("a9 80 85 02 4c 28 80")
    rom[0x1b00:0x1b00+len(entry)]=entry
    # Restart only the speculative check. Reset SP, direct page and DBR.
    retry=bytes.fromhex("e2 20 a5 02 c9 80 d0 03 4c 00 80")+failure
    rom[0x1b40:0x1b40+len(retry)]=retry
    rom[0xdc:0xdf]=bytes.fromhex("4c 40 9b")
    return bytes(rom)


def stage(b):
    prior(b)
    f=b/"sink-program.hex"
    f.write_bytes("".join(f"{v:02x}\n" for v in warm(bytes.fromhex(f.read_text()))).encode())


if __name__=="__main__":
    raise SystemExit(build(Path(sys.argv[1]),stage))
