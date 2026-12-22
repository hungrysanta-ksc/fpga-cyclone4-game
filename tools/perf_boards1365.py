# SPDX-License-Identifier: MIT
"""Replay the same Galaga data on both links. SPI service counts are not FPS."""
import sys,json,hashlib
from prepare_boards1365 import OUT,BASE
from wire_galaga1304 import Trial,blocks,Machine,palette
from wire_galaga1306 import change
from galaga1306 import pictures
from edge_galaga1309 import scenes

def counts(target,mode,rows,layout):
    t=Trial(target,mode,layout)
    stream=[blocks(p,generation=g) for g,(_,p,_) in enumerate(rows,1)]
    t.restart(stream)
    for g in range(1,len(stream)+1):assert t.play_frame(g)
    assert t.calls.count(0xea)==len(stream)
    stats=dict(frames=len(stream),e8=t.calls.count(0xe8),empty=t.peer.empty,
               obj=t.peer.obj,groups=t.peer.groups,ea=t.calls.count(0xea),
               spi=hashlib.sha256(b''.join(bytes(v) for v in t.trace)).hexdigest())
    for fault in ('identity','stop'):
        t.restart(stream)
        for i in (1,2):assert t.play_frame(i)
        cold=t.trace.copy()
        t.cut=fault
        assert not t.play_frame(3)
        t.restart(stream)
        for i in (1,2):assert t.play_frame(i)
        assert t.trace==cold
        stats[fault]=True
    return stats

def perf(arm):
    a=Machine(arm/'debug/link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    edges=list(scenes())
    windows={'first':[v for v in edges if v[0]<=300],'last':[v for v in edges if v[0]>=3301],
              'action':list(pictures())}
    assert len(edges)==629 and len(windows['action'])==898
    report={}
    for window,rows in windows.items():
        for phase in (0,1):
            key=f'{window}-{phase}'
            data=[v for v in rows if v[0]%2==phase]
            pair={}
            for mode in ('debug','release'):
                # Compare both targets separately so differences cannot cancel across banks.
                timeline=change(arm,mode,data,a)
                assert len(timeline)==len(data)
                wire=[counts(t,mode,data,a) for t in (BASE,arm)]
                assert wire[0]==wire[1],(key,mode,wire)
                pair[mode]=dict(**wire[1],pixels=57344*len(data),map_wire=sum(r['wire'] for r in timeline))
                print(key,mode,pair[mode],flush=True)
            assert pair['debug']==pair['release']
            report[key]=pair['debug']
            (arm/'galaga-compare.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':perf(OUT/sys.argv[1])
