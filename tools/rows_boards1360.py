# SPDX-License-Identifier: MIT
"""Independent reconstruction of the constant-palette MMC5 hit sequence."""
from replay_boards1360 import T
from plan_cart1106 import fields
import sys

def source(path):
    pixels=[bytearray() for _ in range(224)]
    cells=[[] for _ in pixels]
    scroll=[None]*224
    colors=set()
    for s in path.read_bytes().splitlines():
        _,p,sy,sx,c=s.split()
        v=int(p.replace(b'x',b'0'),16)
        y,x=int(sy,16)-8,int(sx,16)
        if 0<=y<224 and 2<=x<=257:
            assert x==len(pixels[y])+2
            pixels[y].append(int(c,16))
        line=(v>>317&511)-8
        dot=v>>308&511
        if dot==1 and 0<=line<224:
            colors.add(v>>1&((1<<192)-1))
            scroll[line]=(v>>222&32767)|((v>>207&32767)<<15)|((v>>204&7)<<30)|((v>>201&7)<<33)|((v>>193&255)<<36)
        if v>>297&1 and (dot>=321 or dot<=248):
            at=line+(dot>=321)
            if 0<=at<224:cells[at].append(((v>>241&65535)|((v>>291&3)<<16),v>>237&7))
    assert len(colors)==1 and all(len(p)==256 for p in pixels) and all(len(row)==33 for row in cells)
    return pixels,cells,scroll,colors.pop()&63

def describe(root,k,edition=1359):
    pixels,cells,scroll,bg=source(root/(k+'-pins.txt'))
    original=[]
    discarded=[]
    last=None
    for y,cell in enumerate(cells):
        data=[v for v,f in cell]
        if data!=last:
            if last and cell[0][1] and pixels[y]==bytes([bg])*256 and len(discarded)<7:
                discarded.append(y)
                last=None
            else:
                original.append(y)
                last=data
    extra=list(range(original[32],224)) if len(original)>32 else []
    raw=sorted(set(extra+discarded))
    parts=fields(k,OUT=root,edition=edition)
    if parts[0]:
        maps,rows,_,_,raster,pal,_,patches=parts
        assert [i for i,r in enumerate(raster) if r>>49&1]==raw
        assert len(patches)==256*len(raw)
        for y,cell in enumerate(cells):
            if y in raw:
                pos=raw.index(y)
                assert raster[y]==(1<<49)|(pos<<50)
                assert pixels[y]==bytes(patches[pos*256:pos*256+256])
            else:
                offset=(rows[y]>>3)*33
                assert maps[offset:offset+33]==[v for v,f in cell]
                assert rows[y]%8==cell[0][1] and raster[y]==scroll[y],(y,hex(raster[y]),hex(scroll[y]))
    return dict(groups_needed=len(original),existing_raw=discarded,spill=extra,raw=raw)
if __name__=='__main__':
    edition=1359 if sys.argv[1]=='base' else 1360
    for k in sys.argv[2:]:print(k,describe(T/sys.argv[1],k,edition))
