# SPDX-License-Identifier: MIT
"""Recheck the live beam on dense groups including 12 short VRAM DMAs."""
from unittest.mock import patch
import json
from receiver_nes_joint1285 import fixed_encoder, boot, LOADER_SOURCE, ROOT as PREV, GATE
from stage_nes_joint1288 import ROOT
LIMIT='reserve1288'

SAFE='beam1288'

def make(name=LIMIT):
    ref=PREV/GATE
    body=bytearray((ref/'body.bin').read_bytes())
    assert body[0xc48:0xc4b]==bytes.fromhex('c9 a0 05')
    # 704 data bytes + 12 x 96 setup leave 2336. Round to next 64.
    # Force the existing full/short live beam test below 2368.
    body[0xc49:0xc4b]=bytes.fromhex('40 09')
    if name==SAFE:
        # A full 512 + 544 B pair and PPU commit need up to eleven lines.
        assert body[0xddf:0xde1]==bytes.fromhex('c9 f2')
        body[0xde0]=236
    dest=ROOT/name
    labels=json.loads((ref/'labels.json').read_text())
    with patch.object(boot,'encode',fixed_encoder):
        boot.build(LOADER_SOURCE,dest,bytes(body),labels,compact_mvn=True,minimum=2,short_pairs=True)
    info=json.loads((dest/'build.json').read_text())
    assert info['physical_free_B']>=0
    rom=bytes.fromhex((ref/'sink-program.hex').read_text())
    path=dest/'sink-program.hex'
    new=bytes.fromhex(path.read_text())
    assert len(new)==5120 and len(rom)==7168 and new[5056:]==rom[5056:5120]
    data=new+rom[5120:]
    assert sum(a!=b for a,b in zip(data,rom,strict=True))==2+(name==SAFE)
    path.write_text(''.join(f'{x:02x}\n' for x in data),newline='\n')
if __name__=='__main__':
    import sys
    make(sys.argv[1] if len(sys.argv)>1 else LIMIT)
