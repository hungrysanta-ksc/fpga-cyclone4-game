# SPDX-License-Identifier: MIT
"""Rebuild stable MMC5 extended-attribute rows directly from Mesen NMI snapshots.
Validate against existing RTL and Mesen; never assume a static split on arbitrary games.
"""
import json,sys
from unittest.mock import patch
from collections import Counter
from PIL import Image
from functools import lru_cache
from path1454 import OUT
from path1454_scene import CASES
import town1452_arm as worker
import town1453_arm as live
from town1453 import OUT as OLD

@lru_cache(None)
def history(folder):
    events=folder/'events.txt'
    if folder==OLD:events=OLD.parents[1]/'nes-window1452/town/events.txt'
    byframe={}
    for line in events.read_text().splitlines():
        if line.startswith('END'):continue
        byframe.setdefault(int(line.split()[0]),[]).append(line)
    return byframe


def raster(folder,n):
    # No visible register changes on these selected frames.
    scroll=[]
    for line in history(folder)[n-1]:
        _,row,dot,a,v=line.split()
        if a=='2005':
            assert int(row)>=240
            scroll.append(int(v,16))
    assert len(scroll)>=2
    return scroll[-2:]

def rebuild(folder,n):
    cap=folder/f'ref/jbk{n}'
    s=(cap/'checkpoint.bin').read_bytes()
    meta=(cap/'state').read_bytes().split(b'\n')[0].split()
    ctrl,mask=map(int,meta[7:9])
    assert ctrl&0xfc==0xa8 and mask&0x1e==0x18
    hx,vy=raster(folder,n)
    left=(hx>>3)|((ctrl&1)<<5)
    t=(hx>>3)|((vy>>3)<<5)|((ctrl&3)<<10)|((vy&7)<<12)
    mapping={}
    if folder==OUT:
        for line in history(folder)[n-1]:
            f,y,dot,reg,value=line.split()
            y,dot,reg,value=int(y),int(dot),int(reg,16),int(value,16)
            if 0<=y<240 and 0x5c00<=reg<=0x5fff:
                mapping[reg-0x5c00]=(y,dot,value)
        previous=(cap.parent/f'jbk{n-1}/checkpoint.bin').read_bytes()
    maps=[];lines=[];rasters=[]
    for y in range(224):
        coarse,fine=divmod(vy+8+y,8)
        cy=coarse%30
        cells=[]
        for k in range(33):
            cx=(left+k)&63
            at=cy*32+(cx&31)
            attr=s[776+at]
            if at in mapping:
                row,dot,value=mapping[at]
                assert attr==value
                # The first two columns are prefetched on the previous scanline.
                # During Talk, MMC5 ExRAM writes straddle the upper border.
                sample=(y+8,1+(k-2)*8) if k>=2 else (y+7,321+k*8)
                if sample<(row,dot):attr=previous[776+at]
            cells.append((attr<<8)|s[263944+at+(cx//32)*1024])
        if not maps or cells!=maps[-33:]:
            maps.extend(cells)
        lines.append((len(maps)//33-1)*8+fine)
        x=(left+2)&63
        v=(cy<<5)|(fine<<12)|(x&31)|((x&32)<<5)|((((ctrl>>1)^(coarse//30))&1)<<11)
        rasters.append(v|(t<<15)|((hx&7)<<30)|(5<<33)|(24<<36))
    # 8x16 NES sprites. Intersect visible rows with the eight per-scanline ranks.
    previous=[None]*8
    objs=[]
    for y in range(224):
        r=0
        for i in range(520,776,4):
            sy,tile,attr,sx=s[i:i+4]
            dy=y-(sy-7)
            if not 0<=dy<16:continue
            fy=15-dy if attr&128 else dy
            index=((tile&1)<<8)|(tile&254)|(fy>>3)
            tag=(s[272+(index>>6)]<<6)|(index&63)
            top=(sy-7+(dy&8))&511
            key=(tag&8191)|(top<<13)|(sx<<22)|(attr<<30)|(r<<46)|((tag>>13)<<49)
            pos=previous[r]
            if pos is None or objs[pos]&~(255<<38)!=key:
                previous[r]=pos=len(objs)
                objs.append(key)
            objs[pos]|=1<<(38+(fy&7))
            r+=1
            if r==8:break
    colors=[s[64+8*(i%4)+i//4] for i in range(32)]
    return [maps,lines,objs,[],rasters,colors,[],[]],s[1800:263944],None

def check():
    for axis,folder,n,count in [('up',OLD,103,5),('left',OLD.parents[1]/'nes-window1452/town',147,4)]:
        with patch.object(worker,'OUT',folder):
            for offset in range(count):
                (d,pattern,_),_=worker.load(offset)
                parts,pat,_=rebuild(folder,n+offset)
                assert pat==pattern
                for k,(a,b) in enumerate(zip(d,parts)):
                    if a!=b:print(axis,n+offset,k,len(a),len(b),[(i,hex(v),hex(t)) for i,(v,t) in enumerate(zip(a,b)) if v!=t][:6])
                assert d==parts

def trial(target='base'):
    from town1453_fold import literal
    arm=OLD.parent/'candidate' if target=='base' else OUT.parent/target
    report={}
    expected=json.loads((OUT/'base-frames.json').read_bytes()) if target!='base' else None
    picture=worker.cpu.picture
    for name,(start,size,_) in CASES.items():
        frames=[rebuild(OUT,n) for n in range(start+1,start+size+1)]
        blocks=[worker.cpu.video.blocks(f[0],generation=i+1) for i,f in enumerate(frames)]
        data=list(zip(frames,blocks))
        masks=[0]
        for i in range(1,len(frames)):
            a,b=frames[i-1][1],frames[i][1]
            clean=255
            for j in range(0,len(a),1024):
                if a[j:j+1024]!=b[j:j+1024]:
                    clean&=~(1<<((j//1024)&7))
            masks.append(clean)
        def bind(packets,g,mask):
            return literal(packets,g,masks[g-1] if mask else 0)
        def observe(*args):
            value=picture(*args)
            seen.append(value)
            return value
        for mode in ('release','debug'):
            seen=[]
            with patch.object(worker,'rebind',bind),patch.object(worker.cpu,'picture',observe):
                r=live.play(arm,mode,data)
            assert len(seen)==size
            diff=[]
            for i,pix in enumerate(seen):
                with Image.open(OUT/f'ref/jbk{start+i+1}/jbk.png') as img:
                    rgb=img.convert('RGB').crop((0,8,256,232)).tobytes()
                table={}
                for j,c in enumerate(pix):
                    table.setdefault(c,Counter())[rgb[3*j:3*j+3]]+=1
                conv={c:hist.most_common(1)[0][0] for c,hist in table.items()}
                assert len(conv)==len(set(conv.values()))
                diff.append(sum(conv[c]!=rgb[3*j:3*j+3] for j,c in enumerate(pix)))
            print(mode,name,'groups',[len(v[0][0])//33 for v in frames],'differences',diff,'masks',masks,'tiles',[x['tiles'] for x in r['traffic']],r['arm_instructions'],flush=True)
            key=mode+'-'+name
            report[key]=dict(first=start+1,diff=diff,clean=masks,groups=[len(v[0][0])//33 for v in frames],sample=r)
            if expected:
                assert expected[key]['sample']['pixels_sha256']==r['pixels_sha256']
    (OUT/(target+'-frames.json')).write_text(json.dumps(report,indent=2))
    assert all(not any(item['diff']) for item in report.values())


if __name__=='__main__':
    check()
    trial(*sys.argv[1:])
