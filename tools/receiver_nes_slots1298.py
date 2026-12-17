# SPDX-License-Identifier: MIT
"""Rebuild the small 65816 receiver on the 1297 warm board."""
from unittest.mock import patch
import sys
from receiver_nes_joint1292 import build as stride,old
from stage_nes_slots1297 import ROOT as ARM
ROOT=ARM.with_name('nes-window1298')

def assemble(src):
    result=bytearray()
    branches={}
    labels={}
    for token in src.split():
        if token.endswith(':'):labels[token[:-1]]=len(result)
        elif token.startswith('@'):
            branches[len(result)]=token[1:]
            result.append(0)
        else:result.extend(bytes.fromhex(token))
    for i,name in branches.items():
        relative=labels[name]-i-1
        assert -128<=relative<128,(name,relative)
        result[i]=relative&255
    return result

def build(b,name):
    assert name in ('row','map','idlemap2','idlemapbatch2','idlemapgroup')
    b=bytearray(stride(b,'stride'))
    def put(a,end,code):
        data=assemble(code)
        assert len(data)<=end-a,(hex(a),len(data),end-a)
        b[a-8192:end-8192]=data.ljust(end-a,b'\xea')
    # Replace three traversals of a row via [dp],Y and stack with
    # one X base in $7f, positive offsets 0,81,162. Bank $00 remains
    # selected for counters. Y still counts bytes in just one table.
    assert b[0x100b:0x1011]==bytes.fromhex('ad2010 18 6d5e')
    put(0x300b,0x314d,'''
    ad2010 18 6d5e12 8570 aa a00000 6474 6476
    row: bf00007f 29ff00 f0 @endrow c98000 b0 @fail
    8578 18 6574 8574 c9e100 b0 @fail
    bf51007f 29ff00 c578 d0 @fail
    bfa2007f 29ff00 c578 d0 @fail
    bf01007f df52007f d0 @fail
    c90300 f0 @raw c90000 d0 @fail
    a93100 857a a91100 857c ad3a12 c91800 f0 @clip
    a90000 8003 clip: a91100 857e 80 @values
    raw: a576 18 6578 8576 a93800 857a a90100 857c 647e
    80 @values
    endrow: 80 @done fail: 4c5631
    values: bf03007f c57a d0 @fail
    bf54007f 38 e92000 c57a d0 @fail
    bfa3007f c57c d0 @fail bfa5007f c57e d0 @fail
    8a 18 690500 aa 98 18 690500 a8 c95100 b0 @fail
    4c1c30
    done: a574 c9e000 d0 @fail a576 cd4012 d0 @fail
    bf51007f 1fa2007f 89ff00 d0 @fail
    98 1a 8578 a0f300
    lengths: b770 c578 d0 @fail c8c8 c0f900 d0 @lengths
    3860
    ''')
    assert b[0x114d:0x1158]==bytes.fromhex('98 1a cd0a10 d002 3860 1860')
    put(0x3158,0x3184,'9c0521 9c0621 a911 8d2c21 9c2d21 9c2f21 ad3a12 c918 d006 a911 8d2e21 60 9c2e21 60')
    # Keep the absolute row loop target in sync with the validator.
    assert b[0x101c:0x1020]==bytes.fromhex("bf00007f")
    # $270 and both endpoints are 8-byte aligned. Compare four words
    # per iteration, returning at the original 32-byte service boundary.
    put(0x35a5,0x35ff,'''
    next: bd0060 dd00e0 d0 @bad bd0260 dd02e0 d0 @bad
    bd0460 dd04e0 d0 @bad bd0660 dd06e0 d0 @bad
    8a 18 690800 aa 291f00 d0 @next ab 8a 4cb839
    bad: ab 4c0036
    ''')
    if 'map' in name:
        # Section 2 has finished its WRAM write before entering $37b2.
        assert b[0x17b2:0x17b8]==bytes.fromhex('ad0012 c90205')
        put(0x37b2,0x37cc,'''
        ad0012 c90202 f0 @serve c90205 d0 @done
        serve: 207737 d003 done: 4c5a27 4caa27''')
    if 'idle' in name:
        # An idle poll in visible lines can compare OAM immediately.
        # At VBlank do the full eligibility, beam and STOP sequence.
        assert b[0x1ad:0x1b0]==bytes.fromhex('20f82d')
        # Leave the entire invalid-alignment JMP $27af intact.
        assert b[0x37e:0x381]==bytes.fromhex('4caf27')
        assert b[0x381:0x390]==b'\xea'*15
        entry=0x2382 if name=='idlemapgroup' else 0x2381
        put(0x21ad,0x21b0,'20'+entry.to_bytes(2,'little').hex())
        put(entry,0x2390,'ad1242 898000 f003 4cf82d 60')
    if name in ('idlemapbatch2','idlemapgroup'):
        # A 384-byte admission plus one setup charge. The original
        # first descriptor is ordinary, and even the smallest raw entry
        # (384+96) or a column cannot fit after it. Keep $1256 at zero.
        assert b[0xb4b:0xb51]==bytes.fromhex('c9fd b03a 801d')
        put(0x2b4f,0x2b89,'''
        c220 ae5212 a0e001
        next: 98 38 ff04407e 90 @end e96000 90 @end a8 8a 690700 aa ec5012 90 @next
        end: e220 ad1242 10 @fresh ad0160 30 @fresh
        c220 9c5612 8e3a10 4cbc2b
        fresh: 4c892b
        ''')
    return bytes(b)

def make(name):
    with patch.object(old,'ROOT',ROOT),patch.object(old,'patch_body',lambda b,_:build(b,name)):
        old.make(name)

if __name__=='__main__':make(sys.argv[1])
