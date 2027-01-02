# SPDX-License-Identifier: MIT
"""Decode linked ARM tile and DMA traffic and compare each pose to the PPU."""
from rtl_cart1466 import *
import rows_cart1466 as rows
import replay_fps1432 as c
from PIL import Image
from collections import Counter,defaultdict
import struct,json
ppu_delta={}
def pose(key,n,variant=None):
    q=OUT/key
    if key=='old':
        folder=q/str(n)/'live'
        battle1450.ROOT=folder.parent
        pattern=bytes(battle1450.native()[1800:9992])
        name='dqk'
    else:
        folder=q
        name=f'p{n}'
        pattern=rows.pattern(key,n)
    if variant:
        folder=OUT/variant/key
        name=f'p{n}'
    p=c.fields(name,OUT=folder,edition=1338)
    pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(folder/(name+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    rgb=Image.open(q/f'ref{n}.png').convert('RGB').tobytes()[8*768:232*768]
    hist=defaultdict(Counter)
    for i,b in enumerate(pix):hist[b][rgb[3*i:3*i+3]]+=1
    miss=len(pix)-sum(max(v.values()) for v in hist.values())
    print(key,n,'ppu',miss,'groups',len(p[0])//33,'exceptions',len(p[3]),'raw',Counter(p[7]).most_common(3))
    # Log the independent console-model discrepancy separately from
    # the lossless check of every collected pixel below.
    assert len(pix)==57344
    bad=[[i%256,i//256] for i,b in enumerate(pix) if hist[b].most_common(1)[0][0]!=rgb[3*i:3*i+3]]
    ppu_delta[key,n]=bad
    if bad:print('Mesen delta',key,n,len(bad),bad[:8])
    return p,pattern,pix
def fold(parts,bank,scroll,oam,count):
    if parts[7] and len(scroll)<1121:
        assert set(parts[7])=={parts[5][0]}
        parts=list(parts)
        parts[4]=[(30<<36) if r>>49&1 else r for r in parts[4]]
        parts[7]=[]
    return original(parts,bank,scroll,oam,count)
original=c.picture
upload=c.video.upload
def masked(trace,bank,oam,cgram,pattern):
    # The older reference assumes unmasked BG short records. Decode
    # the new long-form independently, checking identity fine rows.
    slots=c.video.decode(trace)
    for slot,(desc,tags) in list(slots.items()):
        if desc[0]!=0:continue
        assert not slot[0] and desc[6] in (254,255)
        rows_word=int.from_bytes(desc[7:13],'little')
        tag=int.from_bytes(desc[4:6],'little')
        data=bytearray(16)
        at=14
        for y in range(8):
            low=tag
            if desc[1]>>y&1:
                low=int.from_bytes(desc[at:at+2],'little')
                at+=2
            if desc[6]>>y&1:
                data[y]=pattern[16*low+((rows_word>>(6*y))&7)]
                data[y+8]=pattern[16*tag+8+((rows_word>>(6*y+3))&7)]
        assert at==len(desc)
        bank[0][slot]=bytes(data)
        del slots[slot]
    with patch.object(c.video,'decode',lambda _:slots):
        return upload(trace,bank,oam,cgram,pattern)
def compare(root,key,poses,mode='release'):
    a=c.Trial(root,mode,c.layout(root,mode))
    events=[]
    def view(p,b,s,o,n):
        v=fold(p,b,s,o,n)
        y=0
        edges=[]
        for i in range(0,len(s),5):
            if not s[i]:break
            length,h,d=struct.unpack_from('<BHH',s,i)
            if not edges or edges[-1][1:]!=[h,d]:edges.append([y,h,d])
            y+=length
        e=poses[len(events)][2]
        miss=[j for j in range(224) if v[256*j:256*(j+1)]!=e[256*j:256*(j+1)]]
        print('edges',edges[:10],'miss',len(miss),miss[:10])
        events.append([edges,len(miss)])
        return v
    with patch.object(c,'picture',view),patch.object(c.video,'upload',masked):
        res=c.play(a,132 if key=='old' else 191,poses,False,dirty_pages=[255 if not i or poses[i-1][1]!=f[1] else 0 for i,f in enumerate(poses)])
    return events,res

def samples(key):
    seq=[]
    before=[]
    for n in FRAMES[key]:
        old=OUT/'control'/key/f'replay-1338-p{n}-vsim.log'
        if key=='old':old=OUT/key/str(n)/'live/replay-1338-dqk-vsim.log'
        control=old.read_text(errors='replace')
        assert '# PASS replay' in control
        if key=='attack':
            assert 'valid=0 errors=0000800' in control
        else:
            before.append(pose(key,n,None if key=='old' else 'control'))
        scene=pose(key,n,'fixed')
        seq.append(scene)
        assert len(scene[0][1])==224
        for y,r in enumerate(scene[0][4]):
            if r>>43&1:assert set(scene[2][y*256:y*256+256])=={scene[0][5][0]}
    report=dict(mesen_delta_xy=[ppu_delta[key,n] for n in FRAMES[key]],frames=FRAMES[key],groups=[len(v[0][0])//33 for v in seq],
                control_drops=len(seq)-len(before))
    if before:
        e,_=compare(BASE/'trial',key,before)
        report['control_changes']=[len(x[0])-1 for x in e]
    for mode in ('debug','release'):
        edges,results=compare(OUT/'trial',key,seq+seq,mode)
        assert all(not x[1] for x in edges)
        report[mode]=dict(scroll=[x[0] for x in edges],**results)
    assert report['debug']['pixels_sha256']==report['release']['pixels_sha256']
    return report

if __name__=='__main__':
    for key in sys.argv[1:] or FRAMES:
        (OUT/(key+'-compare.json')).write_text(json.dumps(samples(key),indent=2))
