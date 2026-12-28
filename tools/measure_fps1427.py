# SPDX-License-Identifier: MIT
"""Check the CS1 vertical map ring using sequential Mesen scenes and linked firmware."""
from functools import lru_cache
from struct import unpack_from
import json
import sys

from check_nes_hybrid1275 import V
from plan_cart1106 import blocks
from prepare_fps1427 import BASE, OUT
from sequence_fps1427 import WINDOWS, source, mesen_palette
from verify_fps1371 import layout, decode, palette
from visible_fps1422 import span
from wire_galaga1304 import Trial


@lru_cache(None)
def table():
    return palette(),mesen_palette()


def emit(arm,mode,frames,board=0x81):
    m=Trial(arm,mode,layout(arm,mode))
    m.restart([blocks(source(k)[0],generation=g) for g,k in enumerate(frames,1)])
    m.uc.mem_write(m.symbols['nes_board_id'],bytes([board]))
    m.peer.delay=2
    v=m.layout['nes_native_video165']
    for i,k in enumerate(frames,1):
        j=len(m.trace)
        assert m.play_frame(i) and m.peer.sent==m.peer.retired
        yield m.trace[j:],tuple(bytes(m.uc.mem_read(V+v[n],length)) for n,length in
            [('map',4096),('oam',544),('cgram',512),('objects',1)])


def upload(trace,bank,oam,cgram,pattern):
    # Bind both CHR planes to the requested physical bank at upload time.
    tiles,page=bank
    for slot,(desc,tags) in decode(trace).items():
        if desc==b'\x82':
            tiles[slot]=bytes(16)
            continue
        assert desc[0] in (128,129) and desc[0]-128==slot[0]
        tag=int.from_bytes(desc[3:5],'little')
        mask=desc[5] if slot[0] else 255
        assert tags==(tag,)*(2*mask.bit_count()) and (tag+1)*16<=len(pattern)
        tiles[slot]=bytes(pattern[16*tag+j] if mask>>(j%8)&1 else 0 for j in range(16))
    scroll=bytearray()
    for q in trace:
        if q[0]!=225 or q[2]<2:continue
        if q[1]==9:
            assert q[2]==4 and len(q)==135
            oam[:112]=q[17:129]
            continue
        if q[1]==10:
            assert q[2]==2 and not any(q[11:13]) and not any(q[15:17])
            body=q[17:-2]
            assert len(body) in (72,136) and not any(body[4:6])
            assert int.from_bytes(body[:4],'little')==int.from_bytes(q[5:9],'little')-2>0
            edge=int.from_bytes(body[6:8],'little')
            assert edge%2==0 and edge+2*((len(body)-8)//64)<=64
            for pos in range(8,len(body),64):
                for y in range(32):
                    at=edge+64*y
                    page[at:at+2]=body[pos+2*y:pos+2*y+2]
                edge+=2
            continue
        offset,data=span(q)
        if q[2]==5:
            assert offset==len(scroll)
            scroll.extend(data)
        else:
            dst={2:page,3:cgram,4:oam}[q[2]]
            assert offset+len(data)<=len(dst)
            dst[offset:offset+len(data)]=data
    seal,=[q[17:-2] for q in trace if q[:2]==b'\xe1\x03']
    assert int.from_bytes(seal[10:12],'little')==len(scroll)
    return scroll


def picture(k,bank,scroll,cgram,oam,count):
    lut,rgb=table()
    tiles,page=bank
    parts,_,expected=source(k)
    colors=[rgb[x] for x in parts[5]]
    for i,index in enumerate(parts[5]):
        pos=2*i if i<16 else 256+32*((i-16)//4)+2*(i%4)
        if not i or i%4:
            assert cgram[pos:pos+2]==lut[2*index:2*index+2],(i,index)
    at=y=0
    assert all(top==240 for top in oam[4*count+1:512:4]) and not any(oam[512:])
    screen=bytearray()
    while scroll[at]:
        n,h,v=unpack_from('<BHH',scroll,at)
        at+=5
        assert 0<n<=127
        for _ in range(n):
            sy=(v+y+1)&255
            sprites=[0]*256
            for i in reversed(range(count)):
                x,top,idx,a=oam[4*i:4*i+4]
                dy=(y-top)&255
                if dy>=8:continue
                row=7-dy if a&128 else dy
                obj=tiles[1,idx]
                for j in range(min(8,256-x)):
                    b=j if a&64 else 7-j
                    pixel=((obj[row]>>b)&1)+2*((obj[8+row]>>b)&1)
                    if pixel:sprites[x+j]=16+4*((a>>1)&3)+pixel+(32 if a&48!=48 else 0)
            for x,obj in enumerate(sprites):
                sx=(h+x)&511
                ptr=(sx>>8)*2048+(sy>>3)*64+((sx>>3)&31)*2
                word=unpack_from('<H',page,ptr)[0]
                assert word&0xd000==0
                data=tiles[0,word&1023]
                b=7-(sx&7)
                px=((data[sy&7]>>b)&1)+2*((data[8+(sy&7)]>>b)&1)
                idx=((word>>10)&3)*4+px if px else 0
                if obj and (not px or not obj&32):idx=obj&31
                screen.extend(colors[idx])
            y+=1
    assert y==224 and not any(scroll[at:])
    assert screen==expected,(k,sum(a!=b for a,b in zip(screen,expected,strict=True)))


def replay(arm,mode,frames,board=0x81):
    banks=[({},bytearray(4096)) for _ in range(2)]
    oam=bytearray([255])*544
    cgram=bytearray([255])*512
    for i,(k,(tx,mem)) in enumerate(zip(frames,emit(arm,mode,frames,board),strict=True)):
        bank=banks[i%2]
        scroll=upload(tx,bank,oam,cgram,source(k)[1])
        assert oam==mem[1] and cgram==mem[2],k
        picture(k,bank,scroll,cgram,oam,mem[3][0])
        yield dict(slots=decode(tx),e1=sum(len(d) for d in tx if d[0]==225),
                   map=sum(len(d) for d in tx if d[0]==225 and d[2]==2),
                   tiles=len(decode(tx)),e9=sum(len(d) for d in tx if d[0]==233))


def run(stride):
    result={}
    for start,end in WINDOWS:
        for phase in range(stride):
            keys=range(start+phase,end,stride)
            ref=None
            for trial,arm in [('1426',BASE),('fast',OUT/'fast'),('scroll',OUT/'scroll')]:
                rows=list(replay(arm,'debug',keys))
                assert rows==list(replay(arm,'release',keys))
                if ref is None:ref=rows
                if trial=='fast':assert ref==rows
                assert all(a['slots']==b['slots'] for a,b in zip(ref,rows,strict=True))
                stats=dict(warm_frames=len(rows)-2,**{n:sum(row[n] for row in rows[2:]) for n in rows[0] if n!='slots'})
                print(keys[0],trial,stats,flush=True)
                result.setdefault(keys[0],{})[trial]=stats
    (OUT/f'map{stride}.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    for step in (2,5):
        run(step)
