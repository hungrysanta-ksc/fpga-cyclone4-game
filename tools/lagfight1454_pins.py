# SPDX-License-Identifier: MIT
"""Decode the battle pin stream, then cross-check every field against RTL."""
from lagfight1454 import ROOT, checkpoint, COUNT
from unittest.mock import patch
from hashlib import sha256
import json


def project(lines):
    rows=[[] for _ in range(224)]
    data=[[] for _ in range(8)]
    pixels=bytearray()
    slots={}
    pending=None
    for raw in lines:
        _,value,sy,sx,sc=raw.split()
        q,y,x,c=(int(w,16) for w in [value,sy,sx,sc])
        if 8<=y<232:
            if q>>308&511==1:
                mask=q>>193&255
                assert mask in (0x18,0x1e)
                pal=[q>>(1+6*i)&63 for i in range(32)]
                if not data[5]:data[5]=pal
                assert pal==data[5]
                data[4].append((mask<<36)|(q>>201&7)<<33|(q>>204&7)<<30|(q>>207&32767)<<15|(q>>222&32767))
            if 2<=x<258:pixels.append(c)
        x=q>>308&511; y=q>>317&511
        bglo,bghi,olo,ohi,ov=[q>>bit&1 for bit in (298,297,296,295,294)]
        obj=olo or ohi
        if not (bglo or bghi or (obj and ov)):continue
        yt=y-8+int(bool(obj or x>=321))
        cell=int(x>=329) if x>=321 else ((x+7)>>3)+1
        if not 0<=yt<224 or (not obj and cell>32):continue
        a=q>>237&8191
        fine=a&7
        key=a>>4
        if bglo or olo:
            pending=a
            continue
        assert pending is not None
        if obj:
            rank=(x-257)//8
            attr=q>>283&255
            top=(yt-(7-fine if attr&128 else fine))&511
            word=(attr<<30)|((q>>275&255)<<22)|(top<<13)|key
            if rank not in slots or slots[rank][0]!=word:
                slots[rank]=word,len(data[2])
                data[2].append(word|(rank<<46))
            data[2][slots[rank][1]]|=1<<(38+fine)
        else:
            assert len(rows[yt])==cell,(yt,cell,len(rows[yt]),x,bglo,bghi,olo,ohi,ov)
            rows[yt].append(((q>>291&3)<<14|key,fine,pending))
        pending=None
    prior=None
    for y,row in enumerate(rows):
        assert len(row)==33
        tags=[e[0] for e in row]
        fine=row[0][1]
        if tags!=prior or fine==0 or fine!=data[1][-1]%8+1:data[0].extend(tags)
        data[1].append((len(data[0])//33-1)*8+fine)
        prior=tags
        for x,(tag,hi,lo) in enumerate(row):
            if fine!=hi or lo>>4!=tag&16383 or lo&7!=hi:
                data[3].append(((lo>>4)<<19)|((33*y+x)<<6)|(hi<<3)|(lo&7))
    return data,bytes(pixels)


def verify():
    from PIL import Image
    import replay_cart1446 as bench
    # Use one fixed color mapping for the whole sequence. Keep same-index
    # object-animation differences visible instead of retiming the reference.
    palette={}
    rgb_frames=[Image.open(ROOT/f'{i}.png').convert('RGB').tobytes()[8*768:232*768]
                for i in range(2,181)]
    rows=[]
    data=checkpoint()
    assert not (ROOT/'run/lag-writes.txt').read_bytes().strip()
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
                assert a==b,(n,kind,len(a),len(b),[(i,l,r) for i,(l,r) in enumerate(zip(a,b)) if l!=r][:4])
            rgb=rgb_frames[n]
            assert len(rgb)==len(pixels)*3
            errors=[i for i,c in enumerate(pixels)
                    if palette.setdefault(c,rgb[3*i:3*i+3])!=rgb[3*i:3*i+3]]
            assert all(57<=i//256<=120 and (34<=i%256<=41 or 214<=i%256<=221)
                       for i in errors),(n,len(errors))
            alternate=None
            if errors:
                rendered=b''.join(palette[c] for c in pixels)
                alternate=2+rgb_frames.index(rendered)
            xs=[(d>>6)&8191 for d in decoded[3]]
            assert all(k//33==131 for k in xs)
            rows.append(dict(frame=n,mesen=n+2,exceptions=len(xs),first=xs[0]%33,
                             hud_mismatches=0,portal_mismatches=len(errors),alternate=alternate,
                             raw=len(decoded[7])//256,objects=len(decoded[2]),
                             pixels=len(pixels),sha=sha256(pixels).hexdigest()))
    report=observe_irq()
    out=dict(generation=4,mapper=85,crc32='a1e48d00',slot='1b',chr_writes=0,rows=rows,irq=report)
    (ROOT/'reference.json').write_text(json.dumps(out,indent=2)+'\n')
    return out


def observe_irq():
    from PIL import Image
    from collections import Counter
    groups={}
    for line in (ROOT/'writes-mesen.txt').read_text().splitlines():
        n,y,x,addr,value,pc=line.split()
        if int(y)<240 and addr in ('2005','2006'):
            groups.setdefault(int(n),[]).append((int(y),int(x),addr,value))
    expected=[('2005','d0'),('2005','08'),('2006','22'),('2006','40'),('2005','00'),('2005','08')]
    assert sorted(groups)==list(range(180))
    for rows in groups.values():
        assert [r[2:] for r in rows]==expected
        assert all(40<=y<=41 for y,x,a,v in rows[:2])
        assert all(y==139 for y,x,a,v in rows[2:])
    obs=[]
    for i,(a,v) in enumerate(expected):
        actual=[(rows[i][0],rows[i][1]) for rows in groups.values()]
        obs.append(dict(reg=a,value=v,early=min(actual),late=max(actual)))
    # Exclude the partially restored first endFrame. Only one HUD marker
    # changes in the covered range, once per 16 nominal NES frames.
    crops=[Image.open(ROOT/f'{i}.png').convert('RGB').tobytes()[146*768:232*768] for i in range(2,181)]
    changes=[k+2 for k in range(1,len(crops)) if crops[k]!=crops[k-1]]
    assert len(set(crops))==2 and changes==list(range(5,181,16))
    return dict(nmis=len(groups),ports=obs,upper_line_pairs=dict(Counter(
        f'{r[0][0]}-{r[1][0]}' for r in groups.values())),lower_hud_changes=changes)


if __name__=='__main__':
    print(verify())
