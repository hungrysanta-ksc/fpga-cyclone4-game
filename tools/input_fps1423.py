# SPDX-License-Identifier: MIT
"""Hold D0 back, vary queue lifetime, and check alternating-bank output per AXD ID."""
from concurrent.futures import ProcessPoolExecutor
from input_fps1421 import Offered
from replay_fps1423 import ARM,BASE,OUT,scenes,stream
from capture_fps1422 import map_rows
from prepare_fps1414 import AXD_IDS
import json
from verify_fps1423 import image

def test(job):
    board,name=job
    seq=scenes('odd')[:7] if name=='sprites' else scenes(name)
    result={}
    for path in (BASE,ARM):
        ref=None
        counts=[]
        for skip,delay in ((0,2),(3,8),(200,8)):
            m=Offered(path,'debug',stream.layout(path,'debug'))
            m.skip,m.result=skip,[]
            m.restart(seq)
            m.uc.mem_write(m.symbols['nes_board_id'],bytes([board]))
            m.peer.delay=delay
            rows=[]
            frames=[]
            for i in range(1,len(seq)+1):
                j=len(m.trace)
                assert m.play_frame(i) and m.peer.sent==m.peer.retired
                rows.append(map_rows(m.trace[j:]))
                frames.append((m.trace[j:],None))
            assert m.calls.count(211)==len(seq)==m.calls.count(234)
            assert m.calls.count(209)==m.calls.count(210)==sum(map(len,seq))
            # A slow credit can interleave palette, tile, and map work
            # differently. Compare each resolved target and seal.
            now=list(image(frames))
            if ref is not None:
                for i,(a,b) in enumerate(zip(now,ref,strict=True)):
                    assert a==b,(board,name,skip,i,[j for j in range(4) if a[j]!=b[j]])
            ref=now
            counts.append(sum(x[0] for x in m.result[2:-1]))
            if skip==200:assert not any(x[1] for x in m.result[2:-1])
        result[path.name]=dict(rows=rows,early=counts)
    return f'{board:02x}-{name}',result

if __name__=='__main__':
    import sys
    more=sys.argv[1:]==['motion']
    cases=('aligned','sprites') if more else ('pair','wide','ten')
    with ProcessPoolExecutor(3) as pool:
        data=dict(pool.map(test,[(b,name) for b in AXD_IDS for name in cases]))
    assert len(data)==len(cases)*len(AXD_IDS)
    (OUT/('motion.json' if more else 'inputs.json')).write_text(json.dumps(data,indent=2))
    print('PASS',len(data),'board and scene combinations')
