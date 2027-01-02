# SPDX-License-Identifier: MIT
"""Verify the transfer ABI on all production selectors using actual map edits."""
from check_fps1492 import OUT,json,trace
from arm_fps1486 import WIDE
def test():
    from check_fps1485 import make_frames
    f=make_frames()[170:185:3]
    # The same transparent pattern with a different palette changes
    # exactly one map word in each reused row, without changing pixels.
    f[2][0][0][9]|=1<<14
    data={}
    ids=json.loads((OUT/'fixed/selectors.json').read_bytes())
    for num,k in ids.items():
        chip=int(num)
        from check_fps1482 import packet,blocks,patch,q
        encoder=packet if k in ('v4c','jbr','m5a','x5u','m12') else blocks
        with patch.object(q.c.video,'blocks',encoder):
            d,tx=trace(OUT/'fixed','release',f,chip)
        cuts=0
        for i,row in enumerate(tx):
            for p in row:
                if p[0]!=225 or p[1] not in (2,4,5) or p[2]!=2:continue
                at=int.from_bytes(p[11:13],'little')
                n=int.from_bytes(p[13:15] if p[1]==2 else p[15:17],'little')
                assert not ((at|n)&1) and 0<n<=4096-at
                if (at|n)&63:
                    assert i>=2 and chip in WIDE
                    cuts+=1
        data[num]=dict(k=k,cuts=cuts,pixels=d['pixels'])
        print(num,k,cuts,flush=True)
    assert len(set(v['pixels'] for v in data.values()))==1
    assert {int(i) for i,v in data.items() if v['cuts']}==WIDE
    (OUT/'compat.json').write_text(json.dumps(data,indent=2))
if __name__=='__main__':test()
