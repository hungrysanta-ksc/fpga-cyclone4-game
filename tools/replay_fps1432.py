# SPDX-License-Identifier: MIT
"""Compare Imur pixel and packet output with two independent banks and delayed receipts."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json
from struct import unpack_from
import sys

from plan_cart1106 import fields
from prepare_fps1432 import BASE, OUT, MODES
from prepare_fps1431 import RTL
from ring_fps1430 import layout, video, words, Trial, R
from test_fps1432 import COUNT, ROOT, SAVE


DIRECT_COLUMNS=(0x84,0xb5)


@lru_cache(None)
def captured(slot, index):
    if slot==1:
        key='dqk'
        folder=RTL
        data=(SAVE.parent/'9ac62bb9-100000-1b-Dragon Que.nsv').read_bytes()
    else:
        key=f'imur{index:02d}'
        folder=ROOT
        data=SAVE.read_bytes()
    pattern=bytearray(data[1836:1836+8192])
    if slot==2:
        for line in (ROOT/'dqk-writes.txt').read_bytes().splitlines():
            frame,y,at,value=line.split()
            if int(frame)>index:continue
            if int(frame)==index:
                assert not 8<=int(y,16)<232
            pattern[int(at,16)]=int(value,16)
    pixels=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,(folder/(key+'-pins.txt')).read_bytes().splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    parts=fields(key,OUT=folder,edition=1338)
    assert len(pixels)==57344 and len(parts[5])==32 and not parts[7]
    return parts,bytes(pattern),pixels


def motion(x,y,slot=1):
    # One tile per step on the saved scene, including a page seam. Rotate
    # source words and update the NES scroll hint together. No FPS model.
    base,pattern,_=captured(slot,0)
    origin=base[4][0]
    h=x+(origin&31)+((origin>>5)&32)
    v=((origin>>5)&31)+y
    p=base[:]
    assert len(p[0])==28*33 and p[1]==list(range(224)) and not p[3]
    p[0]=[base[0][((row+y)%28)*33+(col+x)%32] for row in range(28) for col in range(33)]
    p[4]=[(w&~0x7ff) | (h&31) | ((h&32)<<5) | ((v%30)<<5) for w in base[4]]
    return p,pattern,None


def unpack_raw_rows(parts, scroll):
    # Each 256-pixel line consumes three pairs of bitplanes. Validate
    # the mode, page and screen enables for every row before compositing.
    lines=[y for y,r in enumerate(parts[4]) if r>>49&1]
    assert 1<=len(lines)<=7 and len(parts[7])==256*len(lines)
    assert len(scroll)==1121+(192*len(lines) if len(lines)<=2 else 2048)+249
    raw,hdma=scroll[1121:-249],scroll[-249:]
    if len(lines)>2:
        # Uncompressed Mode 3 tile rows include an explicit 64-color page.
        for tile in range(32):
            for row in range(len(lines)):
                at=64*tile+48+row*2
                assert raw[at:at+2]==bytes([255,0])
        raw=bytes(raw[tile*64+pair*16+row*2+b] for pair in range(3)
                  for row in range(len(lines)) for tile in range(32) for b in range(2))
    for k,size in enumerate(unpack_from('<HHH',hdma,243)):
        assert 1<size<=81 and size%5==1
        table=hdma[81*k:81*k+size]
        assert table[-1]==0
        y=0
        for i in range(0,size-1,5):
            n,mode,b,page,d=table[i:i+5]
            assert 1<=n<=127 and b==d==0
            for row in range(y,y+n):
                if k<2:
                    assert mode==(3 if row in lines else 0)
                    assert page==(0x38 if row in lines else 0x31)+32*k
                else:
                    assert mode==(1 if row in lines else 17)
                    if row in lines:assert page==0
            y+=n
        assert y==224
    decoded={}
    for i,line in enumerate(lines):
        pixels=bytes(sum(((raw[64*((plane//2)*len(lines)+i)+2*(x//8)+plane%2]>>(7-x%8))&1)<<plane
                         for plane in range(6)) for x in range(256))
        assert pixels==bytes(parts[7][i*256:(i+1)*256]),(i,line)
        decoded[line]=pixels
    return decoded


def picture(parts, bank, scroll, oam, count):
    tiles,page=bank
    output=bytearray()
    colors=parts[5]
    raw_rows={}
    if parts[7]:
        raw_rows=unpack_raw_rows(parts,scroll)
        scroll=scroll[:1121]
    pos=y=0
    while scroll[pos]:
        n,h,v=unpack_from('<BHH',scroll,pos)
        pos+=5
        assert 0<n<=127
        for _ in range(n):
            if y in raw_rows:
                output.extend(raw_rows[y])
                y+=1
                continue
            mask=(parts[4][y]>>36)&255
            assert mask&24==24
            sy=(y+1+v)&255
            sprites=[0]*256
            for i in range(count):
                x,top,slot,a=oam[i*4:i*4+4]
                dy=(y-top)&255
                if dy>=8:continue
                obj=tiles[1,slot]
                row=7-dy if a&128 else dy
                for j in range(min(8,256-x)):
                    if sprites[x+j] or (x+j<8 and not mask&4):continue
                    b=j if a&64 else 7-j
                    pixel=((obj[row]>>b)&1)+2*((obj[8+row]>>b)&1)
                    if pixel:sprites[x+j]=16+4*((a>>1)&3)+pixel+(32 if a&48!=48 else 0)
            for x,obj in enumerate(sprites):
                sx=(x+h)&511
                ptr=(sx>>8)*2048+(sy>>3)*64+((sx>>3)&31)*2
                word=unpack_from('<H',page,ptr)[0]
                assert not word&0xd000
                tile=tiles[0,word&1023]
                b=7-(sx&7)
                pixel=((tile[sy&7]>>b)&1)+2*((tile[8+(sy&7)]>>b)&1) if x>=8 or mask&2 else 0
                idx=((word>>10)&3)*4+pixel if pixel else 0
                if obj and (not pixel or not obj&32):idx=obj&31
                output.append(colors[idx])
            y+=1
    assert y==224 and len(output)==57344 and not any(scroll[pos:])
    return output


def play(runner,board,frames,mark_unchanged=True,*,dirty_pages=None,uploads=None):
    # Repacketize as literal inputs. A byte-identical CHR snapshot may use
    # the normal no-CHR-change bit. On any difference use all-dirty.
    blocks=[]
    for i,(parts,pattern,_) in enumerate(frames):
        block=video.blocks(parts,generation=i+1)
        if dirty_pages is not None:
            hdr=bytearray(block[0])
            assert hdr[:2]==b'\xe0\0' and not (int.from_bytes(hdr[10:12],'big')&0xff0)
            hdr[10:12]=(int.from_bytes(hdr[10:12],'big')|((255^dirty_pages[i])<<4)).to_bytes(2,'big')
            block[0]=bytes(hdr)
        elif mark_unchanged and i and frames[i-1][1]==pattern:
            hdr=bytearray(block[0])
            assert hdr[:2]==b'\xe0\0' and hdr[11]&0xf8==0
            hdr[11]|=8
            block[0]=bytes(hdr)
        blocks.append(block)
    runner.restart(blocks)
    runner.uc.mem_write(runner.symbols['nes_board_id'],bytes([board]))
    runner.peer.delay=2
    v=runner.layout['nes_native_video165']
    rr=runner.layout['nes_resident211']
    banks=[({},bytearray(4096)) for _ in range(2)]
    oam,cgram=bytearray([255])*544,bytearray([255])*512
    trace=[]
    digest=sha256()
    for i,(parts,pattern,expected) in enumerate(frames):
        start=len(runner.trace)
        assert runner.play_frame(i+1) and runner.peer.sent==runner.peer.retired
        tx=runner.trace[start:]
        assert words(runner,R+rr['active'],1)==i%2
        bank=banks[i%2]
        packet=[q for q in tx if q[0]==225 and q[2]==2]
        strips=[q for q in packet if q[1]==10]
        for q in strips:
            off=int.from_bytes(q[11:13],'little')
            body=q[17:-2]
            serial,base,col=unpack_from('<IHH',body)
            assert i>=2 and serial==i-1 and base==off
            if not base:
                assert board in DIRECT_COLUMNS and len(body) in (72,136)
                step=64
            else:
                assert base==2048 and len(body) in (54,100)
                step=46
            cols=range(col//2,col//2+(len(body)-8)//step)
            assert not col%2 and cols.stop<=32
            for row in range(step//2):
                for x in range(32):
                    at=base+row*64+x*2
                    if x in cols:
                        k=8+step*(x-cols.start)+row*2
                        bank[1][at:at+2]=body[k:k+2]
                    else:
                        assert bank[1][at:at+2]==banks[1-i%2][1][at:at+2]
        if uploads is not None:
            uploads.append(len(video.decode(tx)))
        scroll=video.upload([q for q in tx if q not in strips],bank,oam,cgram,pattern)
        for name, payload in (('map',bank[1]),('oam',oam),('cgram',cgram)):
            assert runner.uc.mem_read(video.V+v[name],len(payload))==payload,(i,name)
        count=words(runner,video.V+v['objects'],1)
        pixels=picture(parts,bank,scroll,oam,count)
        if expected is not None:
            assert pixels==expected,(i,sum(a!=b for a,b in zip(pixels,expected,strict=True)))
        digest.update(pixels)
        digest.update(cgram)
        trace.append([sum(map(len,packet)),len(packet),len(strips),
                      sum(len(q) for q in tx if q[0]==225),
                      words(runner,R+rr['map_upload'],8).bit_count(),count,
                      sum(len(q) for q in tx if q[0]==225 and q[2] in (3,4))])
    assert runner.calls.count(0xea)==len(frames)
    return dict(pixels_sha256=digest.hexdigest(),frames=len(frames),trace=trace,
                warm_map_bytes=sum(row[0] for row in trace[2:]),warm_map_packets=sum(row[1] for row in trace[2:]))


def evaluate(job):
    name,mode,scene=job
    arm=BASE if name=='1431' else OUT/name
    runner=Trial(arm,mode,layout(arm,mode))
    if scene=='actual':
        scenes={'north':[captured(2,i) for i in range(COUNT)]}
    else:
        scenes={'restore':[captured(1,0)]*3,
                'slot2_up_turn':[motion(x,y,2) for x,y in [(0,0),(0,0),(0,-1),(0,-1),(0,-1),(0,-2),(0,-2),
                                                            (1,-2),(1,-2),(2,-2),(2,-2),(2,-2)]],
                'up_then_right':[motion(x,y) for x,y in [(28,0),(28,0),(28,-1),(28,-1),(28,-1),(28,-2),(28,-2),
                                                          (29,-2),(29,-2),(30,-2),(30,-2),(30,-2)]],
                'left':[motion(x,0) for x in (0,0,-1,-1,-1,-2,-2,-3,-3,-3)],
                'wrap':[motion(2,y) for y in (-13,-13,-14,-14,-14,-13,-13,-13)]}
    result={key:play(runner,0x84,frames) for key,frames in scenes.items()}
    print('PASS',job,{key:r['warm_map_bytes'] for key,r in result.items()},flush=True)
    (OUT/f'{scene}-{name}-{mode}.json').write_bytes(json.dumps(result,indent=2).encode())
    return result


def main(scene):
    jobs=[(name,mode,scene) for name in ('1431','motion','columns','actors') for mode in MODES]
    with ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(evaluate,jobs))
    for i,row in enumerate(rows):
        assert row==rows[i//2*2]
        for key in row:assert row[key]['pixels_sha256']==rows[0][key]['pixels_sha256']
    report=dict(columns=['map_bytes','map_packets','strips','E1_bytes','logical_rows','objects','palette_oam_wire'],
                source=scene,debug_equals_release=True,
                runs={name:row for (name,mode,_),row in zip(jobs,rows,strict=True) if mode=='debug'})
    (OUT/(scene+'.json')).write_bytes(json.dumps(report,indent=2).encode())


if __name__=='__main__':
    main(sys.argv[1])
