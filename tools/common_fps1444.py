# SPDX-License-Identifier: MIT
"""Offer identical large OAM three times on all linked ARM profiles."""
from concurrent.futures import ProcessPoolExecutor
import json
from prepare_fps1433 import ACTIVE
from prepare_fps1444 import ARM,OUT,MODES,PRIOR
from prepare_fps1433 import WAVE
from replay_fps1444 import scroll_rows
from measure_fps1427 import span
from ring_fps1430 import start,Trial,layout
from replay_fps1443 import frame

def test(job):
    mode,ids=job
    parts,_,_=frame(PRIOR/'after','item0')
    m=Trial(ARM,mode,layout(ARM,mode))
    result={}
    for board in ids:
        start(m,board,[parts]*3)
        cost=[]
        for n in range(1,4):
            off=len(m.trace)
            assert m.play_frame(n) and m.peer.sent==m.peer.retired,(mode,board,n)
            pkts=[q for q in m.trace[off:] if q[0]==225 and q[2] in (3,4)]
            assert (len(pkts)==1 and pkts[0][1]==9)==(n==3),(mode,board,n)
            data=bytearray()
            for q in m.trace[off:]:
                if q[0]==225 and q[2]==5:
                    a,payload=span(q)
                    assert a==len(data)
                    data.extend(payload)
            coords=scroll_rows(data)
            stable=set(coords[:143]+coords[144:])=={(0,0)}
            assert stable==(board not in WAVE),(board,coords[:1],coords[-1:])
            cost.append(sum(map(len,pkts)))
        assert m.calls.count(0xea)==3
        result[f'{board:02x}']=cost
    return result

if __name__=='__main__':
    jobs=[(mode,ACTIVE[i:i+6]) for mode in MODES for i in range(0,len(ACTIVE),6)]
    tables={mode:{} for mode in MODES}
    with ProcessPoolExecutor(4) as pool:
        for (mode,ids),rows in zip(jobs,pool.map(test,jobs),strict=True):
            tables[mode].update(rows)
            print(mode,len(tables[mode]),flush=True)
    assert tables['debug']==tables['release'] and len(tables['debug'])==len(ACTIVE)
    (OUT/'common.json').write_text(json.dumps(tables['debug'],indent=2)+'\n')
