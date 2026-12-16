# SPDX-License-Identifier: MIT
"""Keep a local DMA cursor during an already admitted VBlank group."""
import sys
from unittest.mock import patch
from receiver_nes_joint1291 import receiver,old
from stage_nes_joint1292 import ROOT

def build(b,name):
    if name not in ('cursor','stride','stridebyte','strideppu','stridebyteppu'):
        raise ValueError(name)
    b=bytearray(receiver(b,'rows' if name.startswith('stride') else 'local'))
    def put(address,before,after):
        at=address-8192
        expect=bytes.fromhex(before)
        assert b[at:at+len(expect)]==expect,hex(address)
        data=bytes.fromhex(after)
        assert len(data)<=len(expect)
        b[at:at+len(expect)]=data.ljust(len(expect),b'\xea')
    # All special raw and column byte destinations are aligned to $800.
    # Use the original discriminator for every aligned non-raw destination.
    # Retire the local X cursor only after all entries completed.
    put(0x2bce,'''bf02407ec90050f02fc90090f02a890008d01d4a8d1621bf00407e8d0243bf04407e8d0543e220a9018d0b42c220800b22439a00b02880034c52388a18690800aa8e5212ec3a1090b74c0c2b''',
               ''' bf02407e 89ff07 f0 2c 4a 8d1621 bf00407e 8d0243 bf04407e 8d0543 e220 a901 8d0b42 c220  8a18 690800 aa ec3a10 90 d1 8e5212 4c0c2b  c90050 f0 0d c90090 f0 08  22439a00 b0 19 80 dd  4c5238''')
    put(0x3852,'ac5812 d003 4cfe2b 20de31 ad3612 f003 4c2c2c ae5212 4c092c',
               'ac5812 d003 4c0d2c da 20de31 fa ad3612 f003 4c2c2c 4cf22b')
    # Only D7 is sampled. The adjacent status and I/O bytes are read-only.
    if 'byte' not in name:
        put(0x2c80,'e220 ad0160 0d1242 c220 298000 f003 4c7737 60',
               'ad0160 0d1242 298000 f003 4c7737 60')
    if name.endswith('ppu'):
        # A8. Keep both window modes, avoid reloading zero for each store.
        put(0x3158,'a900 8d0521 a900 8d0621 a911 8d2c21 a900 8d2d21 a900 8d2f21 ad3a12 c918 d006 a911 8d2e21 60 a900 8d2e21 60',
                   '9c0521 9c0621 a911 8d2c21 9c2d21 9c2f21 ad3a12 c918 d006 a911 8d2e21 60 9c2e21 60')
    return bytes(b)

def make(name):
    with patch.object(old,'ROOT',ROOT),patch.object(old,'patch_body',lambda b,_:build(b,name)):
        old.make(name)

if __name__=='__main__':
    for name in sys.argv[1:]:make(name)
