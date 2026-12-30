# SPDX-License-Identifier: MIT
"""Compare cursor inputs with an idle reference, RTL fields and native pixels."""
from collections import Counter
from hashlib import sha256
from unittest.mock import patch
import json
import numpy as np
from PIL import Image
import replay_cart1446 as bench
from lagfight1455 import ROOT, COUNT, checkpoint
from lagfight1454_pins import project


def observe(folder):
    rows={}
    for line in (folder/'writes-mesen.txt').read_text().splitlines():
        n,y,x,a,v,_=line.split()
        if int(y)<240 and a in ('2005','2006'):
            rows.setdefault(int(n),[]).append((int(y),int(x),a,v))
    assert sorted(rows)==list(range(1,180))
    expected=[('2005','b0'),('2005','08'),('2006','22'),('2006','40'),('2005','00'),('2005','08')]
    for group in rows.values():
        assert [v[2:] for v in group]==expected
        assert all(40<=v[0]<=41 for v in group[:2])
        assert all(v[0]==139 for v in group[2:])
    timing=[]
    for i,(addr,val) in enumerate(expected):
        times=[v[i][:2] for v in rows.values()]
        timing.append(dict(reg=addr,value=val,early=min(times),late=max(times)))
    # The restore reissues an indexed store at VBlank, then the first NMI
    # prepares the picture. Exclude both partial intervals from PC statistics.
    frames=np.stack([np.asarray(Image.open(folder/f'{n}.png').convert('RGB'))[8:232]
                     for n in range(3,181)])
    changed=np.any(frames!=frames[0],axis=(0,3))
    y,x=np.nonzero(changed)
    portal=(41<=y)&(y<=136)&(((18<=x)&(x<=61)) | ((194<=x)&(x<=237)))
    cursor=(24<=x)&(x<=55)&(150<=y)&(y<=159)
    if folder==ROOT:
        cursor|=(24<=x)&(x<=55)&(169<=y)&(y<=175)
    assert np.all(portal|cursor)
    return frames,dict(samples=len(frames),irq=timing,portals=int(portal.sum()),hud=int(cursor.sum()),
                       changed_elsewhere=int((~(portal|cursor)).sum()))


def dump(packet,pattern):
    with (ROOT/'1a-lines.txt').open('w') as f:
        print('y row fine epoch h raster [33 cells HEX(palette<<14 | CHR tag)] exceptions [x:lowtag/lowfy/highfy]',file=f)
        for y,r in enumerate(packet[1]):
            g=r//8
            raster=packet[4][y]
            cols=' '.join('%04x'%n for n in packet[0][g*33:(g+1)*33])
            ex=' '.join(f"{((e>>6)&8191)%33}:{e>>19:04x}/{e&7}/{(e>>3)&7}" for e in packet[3] if ((e>>6)&8191)//33==y)
            print(f'{y:3} {g:2} {r%8} {(raster>>44)&31} {(raster>>30)&7} {raster:012x} {cols} {ex}'.rstrip(),file=f)
        for c in (509,128):
            print(f'tag {c} H and L {pattern[c*16:c*16+16].hex()}',file=f)
        print('same32-39',packet[0][4*33:5*33]==packet[0][5*33:6*33],file=f)
        print('same128-136',packet[0][17*33:18*33]==packet[0][18*33:19*33],file=f)


def verify():
    frames,active=observe(ROOT)
    idle,silent=observe(ROOT/'idle')
    assert active['hud']>silent['hud']
    assert not (ROOT/'run/lag-writes.txt').read_bytes().strip()
    data=checkpoint()
    rows=[]
    palette={}
    with patch.object(bench,'OUT',ROOT):
        for n in range(COUNT):
            name=f'lag{n:02d}'
            packet,pattern,pixels=bench.frame(name)
            assert pattern==data[1800:9992]
            stream=(ROOT/'captures'/name/'lag-pins.txt').read_bytes().splitlines()
            assert len(stream)==77151
            decoded,image=project(stream)
            assert pixels==image
            for kind,(a,b) in enumerate(zip(decoded,packet,strict=True)):
                assert a==b,(n,kind,len(a),len(b))
            if not n:dump(packet,pattern)
            colors=np.frombuffer(pixels,np.uint8).reshape((224,256))
            for c in np.unique(colors):
                common=Counter(map(tuple,frames[n][colors==c])).most_common(1)[0][0]
                palette.setdefault(c,common)
            lookup=np.zeros((64,3),np.uint8)
            for c,rgb in palette.items():lookup[c]=rgb
            rendered=lookup[colors]
            y,x=np.nonzero(np.any(frames[n]!=rendered,axis=2))
            hud=(24<=x)&(x<=55)&(((150<=y)&(y<=159))|((169<=y)&(y<=175)))
            portal=(41<=y)&(y<=136)&(((18<=x)&(x<=61))|((194<=x)&(x<=237)))
            assert np.all(hud|portal),(n,len(y),min(y),max(y))
            equiv=[i+3 for i,ref in enumerate(frames) if np.array_equal(ref,rendered)]
            assert equiv,n
            xs=[(d>>6)&8191 for d in decoded[3]]
            assert all(k//33==131 for k in xs)
            rows.append(dict(frame=n,mesen=n+3,exceptions=len(xs),first=xs[0]%33,
                             cursor_mismatches=int(hud.sum()),portal_mismatches=int(portal.sum()),
                             idle_same_frame=int(np.any(idle[n]!=rendered,axis=2).sum()),
                             equivalent=equiv,raw=len(decoded[7])//256,objects=len(decoded[2]),
                             pixels=len(pixels),sha=sha256(pixels).hexdigest()))
    assert any(row["idle_same_frame"] for row in rows)
    result=dict(generation=5,slot='1a',mapper=85,crc32='a1e48d00',chr_writes=0,
                idle=silent,active=active,frames=rows)
    (ROOT/'reference.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':print(verify())
