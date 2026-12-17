# SPDX-License-Identifier: MIT
"""Retire a map and try the next small tile without another packet loop."""
import sys
from unittest.mock import patch
import receiver_nes_joint1289 as old
from stage_nes_joint1290 import ROOT as ARM
ROOT=ARM.with_name('nes-window1291')
original=old.patch_body
FINAL=('local','head','tail','joint','rows')
RAW=('tight',)+FINAL
GROUP=('group',)+RAW
MASK=('mask','short')+GROUP
PAIRS=('pair','burst','fast')+MASK
CASES=('chain','fill','both')+PAIRS

def receiver(b,name):
    if name not in CASES:raise ValueError(name)
    b=bytearray(original(b,True))
    def put(address,before,after):
        at=address-8192
        expect=bytes.fromhex(before)
        assert b[at:at+len(expect)]==expect,hex(address)
        data=bytes.fromhex(after)
        assert len(data)<=len(expect)
        b[at:at+len(expect)]=data.ljust(len(expect),b'\xea')
    if name!='fill':
        # Preserve $601d progress, service STOP and pad, then inspect only
        # the next descriptor. X always points to the first unretired entry.
        put(0x36c2,'201936 4c782f','4c9839')
        put(0x39aa,'''a00400 bf00407e 290070 c90040 d0ef 8a 18 690800 aa
                      ec5012 b005 88 d0e6 80df ae5212''',
                     'bf00407e 290070 c90050 b0f2 8014')
        # Recheck the source class after every chained tile. Never chain a
        # second map. Leave the length, beam, STOP and packet tests intact.
        put(0x3a5a,'bf04407e c98101 b009 a8 e220 4cd839','4caa39')
    if name in ('fill','both'):
        put(0x2582,'c94100 9003 a94000','c98100 9003 a98000')
    if name in PAIRS:
        # $2e74 and $38f3 already enforce stricter cutoffs. Only chained
        # tiles <=384 B may now use 253..255. Keep the high-bit check.
        put(0x3a0b,'c9fd b002','')
        put(0x36b6,'50d009','')  # unused bytes between JMP and map return
        # Compare the second 16-byte half in the same WRAM bank. The
        # intervals are [$000,$200) and [$270,$420). At $270 only a
        # single comparison is needed to reach the next 32-byte boundary.
        put(0x35e5,'ab 4cef35','8008')
        put(0x35ef,'8a 18 691000 c90002 d003 a97002 8dda14 60',
                   '8a 18 691000 aa 291f00 d0ab ab 8a 4cb839')
        put(0x39b8,'ea'*12,'c90002 d003 a97002 8dda14 60')
        if name not in ('pair','short'):
            put(0x2582,'c94100 9003 a94000','c90101 9003 a90001')
    if name in MASK:
        # Merge the partial byte once. A16 bit 8 signals a crossing.
        # $6c is the unconsumed unit count, not a byte-sized counter.
        put(0x28a3,'''e220 a56e 3c8012 d056 1d8012 9d8012 a56e 192013
                      992013 066e 9004 4c713a ea c220 c66c d0db''',
                   '''a56e c66c f009 066e 056e c90001 90f3
                      e220 3c8012 d049 856e 1d8012 9d8012 a56e 4c713a''')
        put(0x3a71,'''266e e8 c8 c220 c66c f021 a56c 38 e90800 901c 856c
                      e220 bd8012 d016 a9ff 9d8012 992013 e8 c8 c220
                      a56c d0df 4cc828 4ca328 4c0229''',
                   '''192013 992013 c220 a56c d003 4cc828 e8 c8
                      a90100 856e 4ca528''')
    if name in GROUP:
        # Column DMA can only start at destination $6800 or $a800.
        # All addresses with bit 11 set still use the complete discriminator.
        put(0x2bce,'''bf02407e c90050 f005 c90090 d012 ac5812 f00d 20de31
                      ad3612 d043 ae5212 801b 22439a00 b038 8013'''+'00'*19,
                   '''bf02407e c90050 f02f c90090 f02a 890008 d01d
                      4a 8d1621 bf00407e 8d0243 bf04407e 8d0543
                      e220 a901 8d0b42 c220 800b
                      22439a00 b028 8003 4c5238''')
        put(0x3852,'00'*25,'ac5812 d003 4cfe2b 20de31 ad3612 f003 4c2c2c ae5212 4c092c')
    if name in RAW:
        # Within the short row burst the outer pad service already ran.
        # Retain a live STOP read (and the full latch path) on each row.
        put(0x2c93,'ea'*12,'ad0160 298000 f003 4c1936 60')
        for addr in (0x32ff,0x3321,0x2cbe):
            put(addr,'201936','20932c')
        put(0x2ce0,'4c1936','4c932c')
        put(0x2b46,'''ad3f21 ad3f21 8940 d039 ad3721 ad3f21 8940 f02f
                      ad3d21 eb ad3d21 2901 d024 eb c9e1 901f c9fd b01b''',
                     '20e239 b03e c9fd b03a 801d')
        put(0x2db6,'''ad1242 1038 ad3f21 ad3f21 8940 d02e ad3721 ad3f21
                      8940 f024 ad3d21 eb ad3d21 2901 d019 eb c9e1 9014''',
                     '20e239 b038 8022')
    if name in FINAL:
        # Avoid doing a second pad service between the final STOP probes.
        put(0x2d9e,'ff 8d3e10 38 60','')
        put(0x2c3d,'201936','20932c')
        put(0x2dea,'201936','20932c')
        # $2dbd is in the consolidated beam reader. The normal full
        # palette still requires a sample before 242.
        put(0x2dbb,'8022'+'ea'*12,'ae d814 f01f c9f3 801d')
    if name in ('tail','joint'):
        # Keep DBR, VMAIN and the post-DMA check intact.
        put(0x3158,'a900 8d0521 a900 8d0621 a911 8d2c21 a900 8d2d21 a900 8d2f21 ad3a12 c918 d006 a911 8d2e21 60 a900 8d2e21 60',
                   '9c0521 9c0621 a911 8d2c21 9c2d21 9c2f21 ad3a12 c918 d006 a911 8d2e21 60 9c2e21 60')
    if name in ('head','joint'):
        put(0x2e16,'bf04407e c98101 905d bf00407e 290070 c90050 f051',
                   'bf00407e 290070 c90050 f043 bf04407e c98101 9051')
    if name=='rows':
        # The group and single-descriptor paths both set $1801 / $7f.
        # Column DMA restores $7f before returning. The warm raw routine
        # only changes the VRAM stride. Row 4 follows row 3 in WRAM.
        put(0x32e7,'a90118 8d0043 a97f00 8d0443','800a')
        put(0x2cb9,'c00500 d022 20932c d020 ad2010 09616a 8d0243 a576 091000 8d1621 8e0543 e220 a901 8d0b42 c220 4c932c 60',
                   'c00500 d019 20932c d017 a576 091000 8d1621 8e0543 e220 a901 8d0b42 c220 4c932c 60')
    return bytes(b)

def make(name):
    with patch.object(old,'ROOT',ROOT),patch.object(old,'patch_body',lambda b,_:receiver(b,name)):
        old.make(name)

if __name__=='__main__':
    for name in sys.argv[1:]:make(name)
