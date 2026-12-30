# SPDX-License-Identifier: MIT
"""The omitted OAM tail and palette each need two new receipts after a mismatch."""
from copy import deepcopy
from prepare_fps1443 import ARM,MODES,OUT
from replay_fps1443 import frame,Trial,layout,play
import json

def check():
    parts,pat,_=frame(OUT/'after','item0')
    tail=deepcopy(parts)
    # Change the X coordinate of the last evaluation rank.
    i=max(range(len(tail[2])),key=lambda i:(((tail[2][i]>>46)&7)<<3)|((tail[2][i]>>32)&7))
    tail[2][i]^=1<<22
    palette=deepcopy(tail)
    palette[5][1]^=1
    frames=[(p,pat,None) for p in (parts,tail,palette) for _ in range(3)]
    out={}
    for mode in MODES:
        runner=Trial(ARM,mode,layout(ARM,mode))
        proof=play(runner,0x7d,frames,dirty_pages=[255]+[0]*8)
        costs=[v[6] for v in proof['trace']]
        print(mode,costs,flush=True)
        assert all((n==135)==(k%3==2) for k,n in enumerate(costs))
        out[mode]=costs
    assert out['debug']==out['release']
    return out

def encounters():
    boss=(OUT/'boss.txt').read_text().splitlines()
    item=(OUT/'item.txt').read_text().splitlines()
    on_map={f:(lo,hi,n) for f,lo,hi,n in (map(int,l.split()) for l in (OUT/'next121.txt').read_text().splitlines())}
    assert len(item)==360 and all(list(map(int,l.split()[1:5]))==[0]*4 for l in item[2:])
    for i in range(28):
        offset=1536+(i%4)*64
        assert on_map[3739+i]==(offset,offset+63,64)
        row=boss[216+i].split()
        assert int(row[0])==217+i and int(row[2])==64
        assert list(map(int,row[7].split(',')))==list(range(offset//16,offset//16+4))
    return {'v121':[3739,3766],'v125':[217,244],'static_item_frames_after_restore':358}

if __name__=='__main__':
    (OUT/'negative.json').write_text(json.dumps(dict(encounters=encounters(),tail_change=check()),indent=2)+'\n')
