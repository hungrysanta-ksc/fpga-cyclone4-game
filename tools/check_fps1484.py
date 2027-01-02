# SPDX-License-Identifier: MIT
"""Replay the logged row geometry with independently rendered test cells."""
from arm_fps1484 import OUT,PRIOR,patch
from measure_fps1484 import geometry
from check_fps1482 import load,replay,packet,blocks
from copy import deepcopy
import check_fps1483 as prev
import json,sys

ROOT=OUT/'fixed'
WAVE={0x7c,0x89,0x8b,*range(0x96,0x9a),0x9e,0xa7,0xa2,*range(0xb1,0xb5)}

def fixture(move=None,dx=1,raw=True,fx=3):
    rows,exc=geometry()
    # The NSV log carries directory indices, not physical CHR. Use a
    # deterministic synthetic pattern and distinct maps to force all rows.
    pattern=bytes((i*139+i//16*21+i//97)&255 for i in range(262144))
    maps=[((x+y*5)%64)|(((x+y)&3)<<14) for y in range(30) for x in range(33)]
    raster=[(30<<36)|(fx<<30)|((y//8+15)&31) for y in range(224)]
    if raw:raster[170]=1<<49
    moved=set(move if isinstance(move,tuple) else [move])-{None}
    for y in moved:raster[y]|=dx<<15
    colors=list(range(32))
    pixels=bytearray()
    exceptions={(v>>6)&8191:v for v in exc}
    for y,r in enumerate(rows):
        if raw and y==170:
            pixels.extend(bytes(256))
            continue
        for x in range(256):
            c=(x+fx)//8+(dx if y in moved else 0)
            if c>32:c-=32
            tag=maps[(r>>3)*33+c]
            high=low=tag&16383
            hi=lo=r&7
            if (v:=exceptions.get(y*33+c)) is not None:
                hi,lo,low=v>>3&7,v&7,v>>19
            bit=7-((x+fx)&7)
            val=(pattern[16*low+lo]>>bit&1)+2*(pattern[16*high+8+hi]>>bit&1)
            pixels.append((tag>>14)*4+val if val else 0)
    return [maps,rows,[],exc,raster,colors,[],[0]*256 if raw else []],pattern,bytes(pixels)

def check():
    cases=[fixture(),fixture(62),fixture(62,31),fixture(107,7,False),fixture(218,2),fixture(185,1,True,0),fixture(55,2),fixture(59,31),
           fixture((53,54,55,56,57,58,59,62,63,64,65),1)]
    actual=deepcopy(load(500))
    assert len(set(actual[0][0][:33]))==1
    actual[0][4][13]|=1<<15
    result={}
    for mode in ('release','debug'):
        before=replay(PRIOR/'fixed',mode,cases[:2],expect_error=True)
        assert [s['error'] for s in before]==[0,5]
        prior_pin=replay(PRIOR/'fixed',mode,[actual],expect_error=True)
        print(mode,'before',before,prior_pin,flush=True)
        after=replay(ROOT,mode,cases+[cases[0]])
        pin=replay(ROOT,mode,[actual])
        assert [s['groups'] for s in after['steps']]==[31]*6+[32]*3+[31]
        unsupported=replay(ROOT,mode,[cases[1]],125,expect_error=True)
        print(mode,'after',after,pin,flush=True)
        result[mode]=dict(before=before,after=after,unsupported=unsupported,pin_modified_before=prior_pin,pin_modified_after=pin)
    assert result['release']==result['debug']
    (ROOT/'mixed.json').write_text(json.dumps(result))

def cross():
    ids=json.loads((ROOT/'selectors.json').read_bytes())
    result={}
    base,shifted=fixture(),fixture(62,31)
    for i,k in ids.items():
        encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
        r=replay(ROOT,'release',[base,shifted if int(i) in WAVE else base],int(i),encoder)
        result[i]=r['pixels_sha256']
        print(i,k,r['steps'],flush=True)
    assert len(set(result.values()))==2
    (ROOT/'cross.json').write_text(json.dumps(result))

if __name__=='__main__':
    if 'cross' in sys.argv:cross()
    elif 'regression' in sys.argv:
        with patch.object(prev,'OUT',OUT):prev.check()
    else:check()
