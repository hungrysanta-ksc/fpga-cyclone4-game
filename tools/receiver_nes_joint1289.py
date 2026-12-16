# SPDX-License-Identifier: MIT
"""Remove obsolete pair descriptor stores. Keep each STOP sample and WRAM compare."""
import json
from stage_nes_joint1289 import ROOT
from receiver_nes_joint1285 import ROOT as OLD,GATE,boot,LOADER_SOURCE
from pack_nes_column854 import encode,decode

def patch_body(b,fast=False):
    h=bytes.fromhex
    def put(a,z,s):
        data=h(s)
        assert len(data)<=z-a,(hex(a),len(data))
        b[a-8192:z-8192]=data.ljust(z-a,b'\xea')
    # $1106 and $110e were channel IDs of the retired generic pair loop.
    # Both sources are in WRAM $7f, with the original +$6000/+6200.
    assert b[0xac1:0xad0]==h('ad2010 18 690060 8d0011 add814 f005')
    assert b[0xb01:0xb04]==h('201034')
    put(0x2ac1,0x2b01,'4c012b')
    # Prepare just the two channel lengths in X and Y, then launch the
    # exact same palette and OAM pair. DBR stays unchanged.
    put(0x2c5b,0x2ca0,'c220 20c42a')
    put(0x2ac4,0x2b01,'''
        a20200 a07000 add814 d006 a20002 a02002
        a90222 8d0043 ad2010 090060 8d0243 8e0543
        e220 a97f 8d0443 9c2121 a901 8d0b42 c220 60''')
    put(0x2c60,0x2ca0,'''9c0221 a90004 8d0043 ad2010 090062 8d0243 8c0543
        e220 a901 8d0b42 8066''')
    # No pad side effects while comparing a held op9 outside VBlank.
    # Re-enter the full pad/early DMA service at VBlank or on STOP.
    assert b[0x154d:0x1550]==h('207737')
    put(0x354d,0x3550,'20802c')
    put(0x2c80,0x2ca0,'e220 ad0160 0d1242 c220 298000 f003 4c7737 60')
    if fast:
        # Retain the last valid remainder in Y. Any rejected range leaves X
        # at its start. Both length and the original 96-byte charge must fit.
        assert b[0xb8e:0xb94]==h('a96010 8d5612')
        put(0x2b8e,0x2bb7,'''
          a06010 98 38 ff04407e 9010 e96000 900b a8 8a 690700 aa ec5012
          90e8 8c5612 4c8036''')
        # Recheck the beam earlier when less than 1920 bytes remain.
        assert b[0xc48]==0xc9
        b[0xc49:0xc4b]=h('8007')
    return bytes(b)

def make(name):
    src=OLD/GATE
    b=patch_body(bytearray((src/'body.bin').read_bytes()),name=='budget1289')
    stream=encode(b,0,2,short_pairs=True)
    print(name,len(stream),4826-len(stream))
    assert len(stream)<=4826 and decode(stream,0,len(b),2,short_pairs=True)==b
    labels=json.loads((src/'labels.json').read_text())
    labels={k:v for k,v in labels.items() if not 0x2ac1<=v&65535<0x2b01}
    dest=ROOT/name
    boot.build(LOADER_SOURCE,dest,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    assert json.loads((dest/'build.json').read_text())['physical_free_B']>=0
    rom=bytes.fromhex((src/'sink-program.hex').read_text())
    p=dest/'sink-program.hex'
    new=bytes.fromhex(p.read_text())
    assert len(new)==5120 and len(rom)==7168 and new[5056:]==rom[5056:5120]
    p.write_text(''.join(f'{x:02x}\n' for x in new+rom[5120:]),newline='\n')

if __name__=='__main__':
    for name in ('quick1289','budget1289'):make(name)
