# SPDX-License-Identifier: MIT
"""Stress OBJ eviction using Mesen primary OAM, estimated mid-screen banks and a blank background."""
from check_fps1478 import q,OUT,BASE,patch,run,fold
import json,sys


def make(raw,template,pattern,blank):
    ctrl,*banks=raw[14:23]
    assert ctrl&32
    taken=[0]*224
    p=list(template)
    p[0]=[blank]*33
    p[1]=[y%8 for y in range(224)]
    p[2]=[]
    p[3]=p[7]=[]
    p[4]=[30<<36]*224
    pix=bytearray([p[5][0]])*57344
    occluded=bytearray(len(pix))
    for owner in range(64):
        off=23+4*owner
        y,t,a,x=raw[off:off+4]
        first=(t&254)+256*(t&1)
        for half in range(2):
            tile=first+(half^int(bool(a&128)))
            tag=banks[tile>>6]*64+(tile&63)
            top=y-7+half*8
            mask=0
            for i in range(8):
                line=top+i
                if not 0<=line<224 or taken[line]==8:continue
                taken[line]+=1
                f=7-i if a&128 else i
                mask|=1<<f
                lo=pattern[16*tag+f]
                hi=pattern[16*tag+8+f]
                for dx in range(min(256-x,8)):
                    b=dx if a&64 else 7-dx
                    color=(lo>>b&1)+2*(hi>>b&1)
                    index=line*256+x+dx
                    if color and not occluded[index]:
                        occluded[index]=1
                        pix[index]=p[5][16+(a&3)*4+color]
            if mask:
                attr=(a&227)|((owner&7)<<2)
                word=(tag&8191)|((top&511)<<13)|(x<<22)|(attr<<30)|(mask<<38)|((owner>>3)<<46)|((tag>>13)<<49)
                p[2].append(word)
    return p,pattern,bytes(pix)


def compare(names):
    with patch.multiple(q,OUT=BASE.parent/'nes-window1475/idle803',N=1):
        template,pattern,_=q.poses()[0]
    blank=next(i for i in range(512) if not any(pattern[i*16:i*16+16]))
    rows=[list(map(int,s.split())) for s in (BASE/'attackProbe/resume.trace').read_text().splitlines()][2:603]
    for start in [240,420]:
        frames=[make(r,template,pattern,blank) for r in rows[start:start+96:3]]
        data={}
        for trial in names:
            root=BASE/'release1476' if trial=='base' else OUT/trial
            with patch.object(q.b,'fold',fold):
                result,tx,thumb=run(root,'release',frames,162)
            obj=sum(t['obj_tiles'] for t in result['tiles'])
            packets=sum(t[:3]==bytes([225,7,1]) for row in tx for t in row)
            data[trial]=dict(tiles=obj,bulk=packets,thumb=thumb,trace=result['pixels_sha256'])
            print(start,trial,obj,packets,thumb,flush=True)
        assert len({x['trace'] for x in data.values()})==1
        (OUT/f'objects-{start}.json').write_text(json.dumps(data,indent=2))


if __name__=='__main__':compare(sys.argv[1:])
