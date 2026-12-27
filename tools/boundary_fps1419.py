# SPDX-License-Identifier: MIT
"""Exercise fragmented 7-byte BG plans around 15/29-record thresholds."""
from prepare_fps1419 import ARM, BASE
from stream_fps1417 import decode, run, frame, blocks, old_stream
from verify_fps1417 import oam
import json

def test():
    seq=old_stream('closed')[:2]
    sizes=[14,15,16,27,28,29,30,31,43,44,45,46,59,60,61,87]
    for n in sizes:
        f=frame(2988).copy()
        order=list(range(0,n,2))+list(range(1,n,2))
        f[0]=[256+order[(j//33*32+j%33)%n] for j in range(924)]
        seq.append(blocks(f,generation=len(seq)+1))
    result=[]
    for (a,_),(b,_),(c,_) in zip(run(BASE,seq),run(ARM,seq),run(ARM,seq,mode='release'),strict=True):
        assert b==c and decode(a)==decode(b) and oam(a)==oam(b)
        groups=[q[3] for q in b if q[0]==233]
        assert all(1<=n<=16 for n in groups)
        result.append(dict(tiles=len(decode(b)),groups=groups))
    (ARM/'boundary.json').write_text(json.dumps(dict(sizes=sizes,frames=result[2:]),indent=2))
    print('PASS',result[2:])

if __name__=='__main__':test()
