# SPDX-License-Identifier: MIT
"""Check visible TH2 BG rows on the linked ARM during dialogue updates."""
from functools import lru_cache
from pathlib import Path
from collections import Counter
import sys
from palace1450 import ROOT,counts,events
from replay_fps1438 import Trial,layout,play,fields

@lru_cache(None)
def draw(p,pal):
    return tuple(bytes(pal[((p[i]>>j)&1)+(((p[i+8]>>j)&1)<<1)] for j in range(7,-1,-1)) for i in range(8))

def model_frames(route,ref,start,end,fixed):
    r=events(route)
    m=bytearray(r['chr'])
    r['chr']=m
    parts=fields(route+str(ref),OUT=ROOT/'capture',edition=1338)
    frames=[]
    dirty=255
    marks=[]
    previous=None
    for f in range(3560,end):
        if f>=start:
            rows=counts(r,f)
            assert len(rows)>0 and r[f,'N'][0][:3]==r[ref,'N'][0][:3]
            fine=int(r[f,'N'][0][0])>>12
            seq=[]
            indices=[]
            first=None
            pixels=bytearray()
            for i,(s,row) in enumerate(rows):
                words=[]
                for tag,at in row:
                    if tag<0:
                        tag=266 # First blank representative on both checked routes.
                        assert not any(m[16*tag:16*tag+16])
                    p=m[16*tag:16*tag+16]
                    if fixed and p[0] and p==bytes([p[0]])*8+bytes(8):
                        if first is None:first=(p,tag)
                        if first[0]==p:tag=first[1]
                    words.append(tag+16384*at)
                if not seq or seq[-1]!=words:seq.append(words)
                for y in range(s,rows[i+1][0] if i+1<len(rows) else 232):
                    indices.append((len(seq)-1)*8+((y+fine)&7))
                    for tag,at in row[:32]:
                        p=bytes(16) if tag==-1 else bytes(m[16*tag:16*tag+16])
                        pal=bytes([parts[5][0],*parts[5][4*at+1:4*at+4]])
                        pixels.extend(draw(p,pal)[(y+fine)&7])
            flat=sum(seq,[])
            if f==ref and not fixed:assert flat==parts[0] and indices==parts[1]
            key=bytes(pixels)
            if previous!=key or f==ref:
                previous=key
                frames.append(([flat,indices,[],[],parts[4],parts[5],[],[]],bytes(m),key))
                marks.append(dirty)
                dirty=0
        for y,k,v in r[f,'W']:
            m[int(k)]=int(v)
            dirty|=1<<((int(k)>>10)&7)
    return frames,marks

if __name__=='__main__':
    arm=Path(sys.argv[1])
    for route,ref,start,end in [('right',3980,3710,4140),('south',4290,4230,4500)]:
       for fixed in (False,True):
           seq,dirty=model_frames(route,ref,start,end,fixed)
           print('TEST',route,fixed,len(seq),Counter(len(p[0])//33 for p,m,pixels in seq),Counter(dirty),flush=True)
           for mode in sys.argv[2:]:
              trial=Trial(arm,mode,layout(arm,mode))
              print(mode,play(trial,0xbf,seq,False,dirty_pages=dirty)['pixels_sha256'],flush=True)
