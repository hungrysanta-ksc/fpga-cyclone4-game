# SPDX-License-Identifier: MIT
"""Check exact, nonblank pattern rows and fallbacks across an IRQ seam.

No tile in the overwritten 9-line band is assumed to be transparent.
Compare full picture+CGRAM with the previous two-row layout and also
check the emitted scroll words on every line of that band.
"""
from unittest.mock import patch
import json
import battle1451

import replay_cart1446 as bench
import replay_fps1432 as cpu
from prepare_cart1455 import ARM,BASE,MODES,OUT
from lagfight1455 import ROOT


def sample(length,case):
    with patch.object(bench,'OUT',ROOT):
        a,pattern,_=bench.frame('lag00')
    a=[list(row) for row in a]
    assert a[0][17*33:19*33]==[509]*66
    pattern=bytearray(pattern)
    pattern[16*509:16*510]=bytes.fromhex('125689abfedcba987654329876dcfca0')
    a[1][128:137]=[17*8+t for t in range(length)]+[18*8+t for t in range(length-1,8)]
    b=128+length
    assert all((v>>6&8191)//33==131 for v in a[3])
    a[3]=[(v & ~0x7ffff) | (((b-1)*33+((v>>6)&8191)%33)<<6) | (length-2) | ((length-3)<<3) for v in a[3]]
    if case=='palette':a[0][18*33+4]^=0x4000
    if case=='tile':a[0][18*33+3]=128
    if case=='clip':a[0][17*33+32]=128
    if case=='alt':a[3][0]=(a[3][0]&0x7ffff)|(128<<19)
    return a,bytes(pattern),None


def run():
    cases=[(i,'row') for i in range(3,8)]+[(4,k) for k in ('palette','tile','clip','alt')]
    frames=[sample(*t) for t in cases]
    digest=None
    for arm in (BASE,ARM):
        for mode in MODES:
            play=cpu.play
            def board(m,_,seq,*args,**kwargs):return play(m,0xc7,seq,*args,**kwargs)
            with patch.object(cpu,'play',board):
                data=battle1451.transfer(arm,mode,frames)
            res=data['report']
            tables=[[(h,v) for y,n,h,v in row['phases'] for _ in range(n)] for row in data['events']]
            if digest is None:digest=res['pixels_sha256']
            assert digest==res['pixels_sha256'],(arm,mode,res['pixels_sha256'])
            for (span,kind),table in zip(cases,tables,strict=True):
                edge=129 if arm==ARM and kind in ('alt','row') else 128+span
                assert all(table[y][1]==(7 if y<edge else 14) for y in range(128,137)),(span,kind,table[128:137])
                if arm==ARM:assert not any(h for h,v in table)
            print(arm,mode,len(tables),digest,flush=True)
    (OUT/'guard.json').write_text(json.dumps(dict(cases=cases,pixels_cgram=digest,modes=MODES)))


if __name__=='__main__':run()
