# SPDX-License-Identifier: MIT
"""Model 298 moving NT layouts. Use a real RTL frame to check tag/row alignment."""
from collections import defaultdict
from functools import lru_cache
import json,sys
from test_fps1440 import ROOT,WALK,MOVE,source
from prepare_fps1440 import ARM,OUT
from replay_fps1438 import Trial,layout,fields,play


def walk():
    _,pattern=source(MOVE)
    ref=fields(MOVE,OUT=ROOT,edition=1338)
    tiles=[pattern[i:i+16] for i in range(0,len(pattern),16)]
    banks=defaultdict(list)
    tables={}
    for line in (WALK/'nt.trace').read_text().splitlines():
        op,f,*args=line.split()
        f=int(f)
        if op=='B':
            y,d,k,v=map(int,args)
            if k==2 and 3570<=f<3868:
                assert y>=240 or (y%16==15 and 257<d<321)
                banks[f+1].append(v)
        elif op=='N':
            tv,ctrl,mir,data=args
            assert int(mir)==0 and int(ctrl)&16
            tables[f]=(int(tv),bytes.fromhex(data))
        elif op=='F' and 3571<=f<=3868:
            assert int(args[0])==0  # no CHR writes in this interval

    @lru_cache(None)
    def draw(word,fine):
        tag=word&16383
        lo,hi=tiles[tag][fine],tiles[tag][fine+8]
        pixels=[((lo>>j)&1)+2*((hi>>j)&1) for j in range(7,-1,-1)]
        return bytes(ref[5][(word>>14)*4+px if px else 0] for px in pixels)

    frames=[]
    before=[]
    after=[]
    for f in range(3571,3869):
        tv,data=tables[f]
        ox=(tv&31)+((tv>>5)&32)
        oy=((tv>>5)&31)*8+(tv>>12)
        assert ox==62 and len(banks[f])==15
        prior=prior_shared=first=None
        raw=n=0
        pixels=bytearray()
        parts=[[],[],[],[],[],ref[5],[],[]]
        for s in range(8,232):
            y=((oy+s)%240)//8
            fine=(oy+s)&7
            row=[]
            shared=[]
            for i in range(33):
                j=(ox+i)&63
                x=j&31
                a=(j>>5)*1024
                tile=data[a+32*y+x]
                at=(data[a+960+(y//4)*8+x//4]>>((x&2)+2*(y&2)))&3
                assert tile<64 or tile>=128
                tag=tile+256 if tile>=128 else tile+64*banks[f][s//16]
                row.append(tag+(at<<14))
                if i<32:
                    pixels.extend(draw(row[-1],fine))
                if tiles[tag]==bytes(16):
                    if first is None:
                        first=tag
                    tag=first
                shared.append(tag+(at<<14))
            if prior!=row:
                raw+=1
                prior=row
            if prior_shared!=shared:
                n+=1
                parts[0].extend(shared)
                prior_shared=shared
            parts[1].append((n-1)*8+fine)
            # Model scroll metadata on this fixed X path. The ARM exercise
            # below deliberately removes sprites to isolate BG pixels.
            v=(fine<<12)|((tv&2048)^(2048 if oy+s>=240 else 0))|(y<<5)
            parts[4].append((ref[4][s-8]&~0x3fffffff)|(tv<<15)|v)
        if f==3581:
            assert parts[0]==ref[0] and parts[1]==ref[1] and (raw,n)==(38,24)
        before.append(raw)
        after.append(n)
        frames.append((parts,pattern,bytes(pixels)))
    assert max(after)<=32 and sum(n>32 for n in before)==264
    return frames,dict(modeled=len(frames),before_over=sum(n>32 for n in before),
                       after_over=sum(n>32 for n in after),max_before=max(before),max_after=max(after))


if __name__=='__main__':
    mode=sys.argv[1]
    frames,report=walk()
    print(mode,report,flush=True)
    runner=Trial(ARM,mode,layout(ARM,mode))
    result=play(runner,0xbf,frames,False,dirty_pages=[255]+[0]*(len(frames)-1))
    report['bg_sha256']=result['pixels_sha256']
    (OUT/f'walk-{mode}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',mode,report)
