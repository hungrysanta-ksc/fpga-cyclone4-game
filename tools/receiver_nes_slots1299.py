# SPDX-License-Identifier: MIT
"""Reduce per-packet receiver setup without changing the queue protocol."""
from unittest.mock import patch
import sys
from receiver_nes_slots1298 import assemble,old,build as build98
from stage_nes_slots1299 import ROOT


def build(b,name):
    b=bytearray(build98(b,'idlemapbatch2'))
    def put(a,end,code):
        data=assemble(code)
        assert len(data)<=end-a,(hex(a),len(data),end-a)
        b[a-8192:end-8192]=data.ljust(end-a,b'\xea')
    # After a chained tile, re-enter the normal prefix admission for a
    # map head ($5000 class). Higher classes return without chaining. No stack growth and no second map without its beam,
    # ownership, STOP, priority and $601d receipt checks.
    assert b[0x19aa:0x19b8]==bytes.fromhex('bf00407e 290070 c90050 b0f2 8014')
    put(0x39aa,0x39b8,'bf00407e 290070 c90050 b00e 8014')
    assert b[0x19c4:0x19cc]==b'\xea'*8
    put(0x39c4,0x39cc,'d0e2 4cf82d')
    if name not in ('column','limit'):raise ValueError(name)
    # The section-5 fill receipt has finished computing all six entries.
    # Use the same held service as a completed map, before the head ACK.
    assert b[0x140d:0x1410]==bytes.fromhex('4c5a27')
    assert b[0x17bf:0x17c2]==bytes.fromhex('207737')
    put(0x340d,0x3410,'4cbf37')
    # Write $4320/$4321 and $4330/$4331 as register pairs.
    put(0x31b2,0x31d8,'''a90405 8d2043 a9042c 8d3043 e220 a97f 8d2443 8d3443 22349400 60''')
    assert b[0x11af:0x11b2]==bytes.fromhex('8d3243')
    # The full 512+544 byte upload needs more time than the short pair.
    assert b[0xddf:0xde1]==bytes.fromhex('c9f2')
    put(0x2ddf,0x2de1,'c9ed')
    # While the column is held only check STOP. Never use held_service
    # here because this map packet has not finished its two-bank check.
    assert b[0x188a:0x188d]==bytes.fromhex('201936')
    if name=='column':put(0x388a,0x388d,'20932c')
    return bytes(b)


def make(name):
    with patch.object(old,'ROOT',ROOT),patch.object(old,'patch_body',lambda b,_:build(b,name)):
        old.make(name)


if __name__=='__main__':
    make(sys.argv[1])
