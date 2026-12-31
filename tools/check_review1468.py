# SPDX-License-Identifier: MIT
"""Replay the same native split, reward and transition on each logical profile."""
from review_cart1468 import *
import check_battle1467 as t
from unittest.mock import patch
import sys
from plan_cart1106 import blocks
def packet(parts,generation):
    # Palette bits follow the longer tile field on 18-bit input boards.
    p=list(parts)
    p[0]=[(tag&16383)|((tag>>14)<<16) for tag in p[0]]
    return blocks(p,wide=True,generation=generation)

def check(trial,mode):
    ids=json.loads((OUT/trial/'selectors.json').read_text())
    p=t.b.pose('old',675,'fixed')
    q,pattern,pix=t.b.pose('end',560,'fixed')
    assert q[1][136:138]==[144,153] and not q[3]
    def tile(tag):
        i=16*(tag&16383)
        return tag>>14,pattern[i:i+16]
    assert all(tile(x)==tile(y) for x,y in zip(q[0][18*33:19*33],q[0][19*33:20*33]))
    del q[0][18*33:19*33]
    q[1][:]=[v-8 if v>=19*8 else v for v in q[1]]
    result={}
    from traceback import print_exc
    for i,k in ids.items():
        chip=int(i)
        try:
            root=OUT/trial
            a=t.c.Trial(root,mode,t.c.layout(root,mode))
            encoder=packet if k in ['v4c','jbr','m5a','x5u','m12'] else blocks
            with patch.object(t.c,'picture',t.b.fold),patch.object(t.c.video,'upload',t.b.masked),patch.object(t.c.video,'blocks',encoder):
                r=t.c.play(a,chip,[p],False,dirty_pages=[255])
                # Cold start for different ROM and three frames through both banks
                a=t.c.Trial(root,mode,t.c.layout(root,mode))
                s=t.c.play(a,chip,[(q,pattern,t.inset(pix))]*3,False,dirty_pages=[255]*3)
            result[i]=[r['pixels_sha256'],s['pixels_sha256']]
            print('PASS',k,i,flush=True)
        except Exception:
            print('FAIL',k,i,flush=True)
            print_exc()
    (OUT/trial/(mode+'-checks.json')).write_text(json.dumps(result))
    assert result.keys()==ids.keys() and len({tuple(x) for x in result.values()})==1

if __name__=='__main__':check(*sys.argv[1:])
