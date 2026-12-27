# SPDX-License-Identifier: MIT
"""Reconstruct the sprite-free NES cuts from alternating banks and ARM wire bytes."""
from functools import lru_cache
from io import BytesIO
from struct import unpack_from
from PIL import Image
import capture_fps1422 as cut
import stream_fps1417 as stream
from verify_fps1371 import palette
from late_fps1420 import mesen_palette

@lru_cache(None)
def source(k):
    folder=cut.OUT if 2332<=k<2420 else cut.src.CAP
    raw=(folder/f'u{k+1}.trace').read_bytes()
    mem=cut.ram(k+1) if folder==cut.OUT else bytes(cut.src.state(f'u{k+1}'))
    img=Image.open(BytesIO(raw[raw.index(b'\x89PNG'):])).convert('RGB')
    return mem[784:8976],bytes(mem[64+8*(i%4)+i//4] for i in range(32)),img.crop((0,8,256,232)).tobytes()

def span(q):
    off=int.from_bytes(q[11:13],'little')
    size=int.from_bytes(q[15:17],'little')
    data=q[17:-2]
    if q[1]==2:size=len(data)
    else:assert q[1] in (4,5,8) and not size%len(data)
    return off,data*(size//len(data))

def apply(tx,bank,oam,cgram,pattern):
    # Only the compact, identity BG path occurs on the measured frames.
    # Bind the bitmap at upload time so a later CHR change cannot fix stale VRAM.
    tiles,page=bank
    for (obj,slot),(descriptor,tags) in stream.decode(tx).items():
        if obj:continue
        if descriptor==b'\x82':
            assert slot==0
            tiles[slot]=bytes(16)
        elif descriptor[0]==128:
            assert len(tags)==16 and len(set(tags))==1 and 0<=tags[0]<512
            start=tags[0]*16
            tiles[slot]=pattern[start:start+16]
        else:tiles[slot]=None
    scroll=bytearray()
    for q in tx:
        if q[0]!=225 or q[2]<2:continue
        typ=q[2]
        if q[1]==9:
            assert typ==4 and len(q)==135
            oam[:112]=q[17:129]
            continue
        off,data=span(q)
        if typ==5:
            assert off==len(scroll)
            scroll.extend(data)
        else:
            buf={2:page,3:cgram,4:oam}[typ]
            assert 0<=off<=len(buf)-len(data)
            buf[off:off+len(data)]=data
    seal,=[q[17:-2] for q in tx if q[:2]==bytes([225,3])]
    assert int.from_bytes(seal[10:12],'little')==len(scroll)
    return scroll

def render(bank,scroll,colors):
    tiles,page=bank
    # Use HDMA at the actual destination row, including the SNES line offset.
    result=bytearray()
    y=at=0
    while scroll[at]:
        count,h,v=unpack_from('<BHH',scroll,at)
        assert 0<count<=127
        at+=5
        for _ in range(count):
            sy=(y+1+v)&255
            for x in range(256):
                sx=(x+h)&511
                address=(sx>>8)*2048+(sy>>3)*64+((sx>>3)&31)*2
                word=unpack_from('<H',page,address)[0]
                assert word<0x4000 and ((word>>10)&7)<4
                bitmap=tiles[word&1023]
                assert bitmap is not None, 'expected identity BG tile in sprite-free cut'
                shift=7-(sx&7)
                px=((bitmap[sy&7]>>shift)&1)|(((bitmap[8+(sy&7)]>>shift)&1)<<1)
                result.extend(colors[4*((word>>10)&3)+px if px else 0])
            y+=1
    assert y==224 and not any(scroll[at:])
    return result

def check(arm,mode,seq,frames):
    banks=[({},bytearray(4096)) for _ in range(2)]
    oam=bytearray([255])*544
    cgram=bytearray([255])*512
    lut,rgb=palette(),mesen_palette()
    rows=[]
    total=0
    for i,(k,(tx,calls)) in enumerate(zip(frames,stream.run(arm,seq,mode=mode),strict=True)):
        bank=banks[i%2]
        # In the wide setup all three map histories use the same CHR as 2318.
        pattern,pal,image=source(2318 if k is None else k)
        scroll=apply(tx,bank,oam,cgram,pattern)
        if k is None:continue
        assert not any(oam[512:]) and all(y==240 for y in oam[1:512:4]),k
        for j,idx in enumerate(pal[:16]):
            assert cgram[2*j:2*j+2]==lut[2*idx:2*idx+2],(k,j,idx)
        actual=render(bank,scroll,[rgb[v] for v in pal])
        assert actual==image,(k,sum(a!=b for a,b in zip(actual,image,strict=True)))
        rows.append(cut.map_rows(tx))
        total+=len(image)//3
    return dict(pixels=total,frames=len(rows),rows=rows,mismatch=0)

def run(arm,mode):
    result={}
    result['pair']=check(arm,mode,cut.entry(),[666,667,670,674])
    for start in (2332,2333):
        seq=cut.mid(start)
        for k in range(start+6,2371,2):
            assert source(k)[0]==source(start)[0]
            cut.append(seq,cut.frame(k),True)
        result[f'wide{start}']=check(arm,mode,seq,[None]*5+list(range(start,2371,2)))
    for start,n,stride in ((668,7,3),(2987,10,3)):
        result[f'cut{start}']=check(arm,mode,stream.series(start,stride,n),[None,None]+list(range(start,start+stride*n,stride)))
    return result

if __name__=='__main__':
    from pathlib import Path
    import sys
    print(run(Path(sys.argv[1]),sys.argv[2]))
