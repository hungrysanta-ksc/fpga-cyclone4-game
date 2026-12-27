# SPDX-License-Identifier: MIT
"""Reuse private Mesen captures for the last active images before the 38.6 s cut."""
from functools import lru_cache
from unittest.mock import patch
import capture_fps1417 as source
import cadence_fps1419 as cadence
import late_fps1420 as late
from objects_fps1415 import ranked
from stream_fps1417 import blocks, pins, run, stats
from prepare_fps1421 import ARM

@lru_cache(None)
def ram(n):
    return bytes(source.state(f'u{n}'))

@lru_cache(None)
def timing():
    from io import BytesIO
    from PIL import Image
    a,b=[(cadence.OUT/(name+'.trace')).read_bytes() for name in ('pc01','pc02')]
    assert a==b
    rows=[list(map(int,line.split())) for line in a.splitlines()]
    assert rows[2319][0]==2319 and 38.60<rows[2319][2]/cadence.HZ<38.61
    assert all(not t[8] for t in rows[2321:2333])
    assert all(not t[6] for t in rows[2322:2333])
    raw=(source.CAP/'u2333.trace').read_bytes()
    img=Image.open(BytesIO(raw[raw.index(b'\x89PNG'):])).convert('RGB')
    assert img.crop((0,8,256,232)).getbbox() is None and ram(2333)[64]==15
    return rows

@lru_cache(None)
def raster():
    # The captured 668 pins have the same vertical scroll, PPUCTRL and
    # PPUMASK. At 2311..2320 both VRAM addresses are 14 coarse X cells east.
    # The horizontal subcell scroll of zero is checked against the PNGs.
    original=pins(668)[4]
    assert len(original)==224 and all((v>>15)&0x7fff==896 for v in original)
    return [v+14+(14<<15) for v in original]

@lru_cache(None)
def frame(k):
    assert 2302<=k<=2320
    meta=(source.CAP/f'u{k+1}.trace').read_bytes().split(b'\n',1)[0].split()
    assert [int(meta[i]) for i in (7,8,15,16)]==[176,30,2960,910]
    mem=ram(k+1)
    palette=[mem[64+8*(i%4)+i//4] for i in range(32)]
    nt=mem[8976:11024]
    bg=[]
    for y in range(28):
        row=(raster()[8*y]>>5)&31
        for x in range(14,14+33):
            base,col=x//32*1024,x%32
            attr=nt[base+960+row//4*8+col//4]>>((row&2)*2+(col&2))&3
            bg.append(256+nt[base+row*32+col]+(attr<<14))
    objects=ranked(176,mem[520:776],mem[784:8976],True)
    return [bg,list(range(224)),objects,[],raster(),palette,[],[]]

def mid(start=2315):
    """Two warmups, three active frames and two solid black controls."""
    assert start in (2315,2316)
    seq=[]
    for k in range(start-4,start+10,2):
        if k<2321:
            assert timing()[k][8]
            row=blocks(frame(k),generation=len(seq)+1)
            if seq:
                assert ram(k+1)[784:8976]==ram(k-1)[784:8976]
                head=bytearray(row[0])
                head[11]|=8
                row[0]=bytes(head)
        else:
            # The hardware clock and Mesen frame numbers are independent. Use
            # black controls for the uniform Mesen frames from 2321.
            assert not timing()[k][8]
            row=blocks([[0]*33,[0]*224,[],[],[0]*224,[15]*32,[],[]],generation=len(seq)+1)
        seq.append(row)
    return seq

def pixels(root=ARM,mode='debug',start=2315):
    with patch.multiple(late, OUT=source.CAP, frame=frame, ram=ram):
        return late.pixels(root,mode,start,3)

if __name__=='__main__':
    for start in (2315,2316):
        for tx,calls in run(ARM,mid(start)):
            print(stats(tx,calls),flush=True)
        pixels(start=start)
