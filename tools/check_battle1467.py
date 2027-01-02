# SPDX-License-Identifier: MIT
"""Check battle frames, bank reuse, border exclusions and the recovery path."""
from prepare_cart1467 import OUT,CHIPS
from edge1467 import inset
import check_battle1466 as b
from unittest.mock import patch
from copy import deepcopy
import guard_cart1466 as guard
import json
c=b.c

def sequence(key):
    poses=[]
    for n in b.FRAMES[key]:
        p,pattern,pix=b.pose(key,n,'fixed')
        poses.append((p,pattern,inset(pix) if key=='end' and n>=416 else pix))
    report={}
    for mode in ('debug','release'):
        edges,result=b.compare(OUT/'trial',key,poses+poses,mode)
        assert all(not x[1] for x in edges)
        report[mode]=result['pixels_sha256']
    assert report['debug']==report['release']
    return report

def check(chip,frames):
    root=OUT/'trial'
    a=c.Trial(root,'release',c.layout(root,'release'))
    borders=[]
    def picture(p,bank,s,o,n):
        v=b.fold(p,bank,s,o,n)
        borders.append([x for x in range(16) if v[152*256+x]!=15])
        return v
    with patch.object(c,'picture',picture),patch.object(c.video,'upload',b.masked):
        c.play(a,chip,frames,False,dirty_pages=[255]*len(frames))
    return borders

def guards():
    p,pattern,pix=b.pose('end',560,'fixed')
    seq=[(p,pattern,inset(pix))]
    for y,x,index in [(152,2,6),(137,11,0),(176,3,0),(144,10,9)]:
        q=deepcopy(p)
        off=33*(q[1][y]>>3)
        q[0][off+x]=q[0][off+index]
        seq.append((q,pattern,None))
    seq.append(seq[0])
    got=check(191,seq)
    assert got==[[9,10]]+[[1,2]]*4+[[9,10]],got
    print('PASS border guards',got)
    return got

if __name__=='__main__':
    report={}
    for key in b.FRAMES:
        report[key]=sequence(key)
    with patch.object(guard,'OUT',OUT):
        for m in ['debug','release']:guard.guard(m)
    report['guards']=guards()
    report['ports']={}
    seq=[b.pose('old',n,'fixed') for n in b.FRAMES['old']]
    # Also test a normal (no bank split in the first border row) input
    # on every board. Collapse only a singleton with identical pattern bytes.
    q,pattern,pix=b.pose('end',560,'fixed')
    assert q[1][136:138]==[144,153] and not q[3]
    def tile(tag):
        i=16*(tag&16383)
        return tag>>14,pattern[i:i+16]
    assert all(tile(x)==tile(y) for x,y in zip(q[0][18*33:19*33],q[0][19*33:20*33]))
    del q[0][18*33:19*33]
    q[1][:]=[v-8 if v>=19*8 else v for v in q[1]]
    reward=[(q,pattern,inset(pix))]*3
    for k,chip in CHIPS.items():
        print('checking',k)
        # Separate ROMs require a cold start, especially with immutable CHR tags.
        report['ports'][k]=check(chip,seq)+check(chip,reward)
    (OUT/'battle.json').write_text(json.dumps(report))
