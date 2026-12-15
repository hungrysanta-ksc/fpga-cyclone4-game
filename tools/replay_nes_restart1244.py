# SPDX-License-Identifier: MIT
"""Bound the two MMC643 LZ passes by run. Retain the independent readback."""
import sys
import struct
from pathlib import Path
from measure_nes_port1165 import Code
import replay_nes_recover1243 as prev


def kernel():
    c=Code(0xa700)
    m=c.absolute
    def capacity():
        # C clear before adding; Y in $2000..$3680 and n <= 127.
        c.emit(0x98,0x18,0x65,0x03)
        m(0xc9,0x3681)
        c.branch(0xb0,"bad")
    def compare(literal):
        label="literal" if literal else "match"
        c.label(label)
        if literal:c.long(0xbf,0x000000)
        else:m(0xbd,0)
        m(0xd9,0)
        c.branch(0xd0,"bad")
        c.emit(0xe8,0xc8,0xc6,3)
        c.branch(0xd0,label)
    c.emit(0x85,3,0x64,4,0xc2,0x20)
    capacity()
    c.emit(0x8a,0x18,0x65,3)
    m(0xc9,0x93a1)
    c.branch(0xb0,"bad")
    c.emit(0xe2,0x20,0x24,2)
    c.branch(0x30,"literal")
    c.emit(0xc2,0x20,0xa5,3,0x3a,0x54,0x7e,0,0xe2,0x20)
    m(0x4c,0x8056)
    compare(True)
    m(0x4c,0x8056)
    c.label("bad")
    m(0x4c,0x8106)
    c.label("reference")
    # The original match-source bound at $809a precedes this entry.
    c.emit(0xda,0xa6,4,0x64,4,0xc2,0x20)
    capacity()
    c.emit(0xe2,0x20,0x24,2)
    c.branch(0x30,"match")
    c.emit(0xc2,0x20,0xa5,3,0x3a,0x54,0x7e,0x7e,0xe2,0x20)
    c.branch(0x80,"next")
    compare(False)
    c.label("next")
    c.emit(0xfa)
    m(0x4c,0x8056)
    return bytes(c.finish()),c.labels["reference"]


Original=prev.Recovery
class Fast(Original):
    @staticmethod
    def link(base,code):
        data=Original.link(base,code)
        patch,ref=kernel()
        assert len(code)<=0x700 and len(patch)<=256
        assert data[0x5d:0x60]==bytes.fromhex("850320") and data[0xae:0xb1]==bytes.fromhex("daa604")
        for off,dest in ((0x5d,0xa700),(0xae,ref)):
            struct.pack_into("<BH",data,off,0x4c,dest)
        data[0x2700:0x2700+len(patch)]=patch
        return data


if __name__=="__main__":
    prev.run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:] or
             ["clean","stop","map","limit","mirror","stale","reblock"],[6,24],Fast)
