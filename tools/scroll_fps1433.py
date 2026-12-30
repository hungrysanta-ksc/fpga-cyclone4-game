# SPDX-License-Identifier: MIT
"""Replay restored PPU data and isolate placement from early map service."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from struct import unpack_from
from unicorn import UC_HOOK_CODE

from prepare_fps1433 import OUT, BASE, TRIALS, MODES
from replay_fps1432 import captured, motion, play, Trial, layout, COUNT


def fixture():
    def path(slot,points):
        return [motion(x,y,slot) for x,y in points]
    # Physical first-row offsets: 0 -> 31 -> ... -> 12, right turn near
    # a nametable boundary as in the second trace. Fixed actors and pattern.
    turn=[(0,0),(0,0)]+[(0,y) for y in range(-1,-21,-1)]
    turn += [(0,-20)]*2+[(x,-20) for x in (1,1,1,2,2,2,3,3,3,4,4,4)]
    return dict(pins=[captured(2,i) for i in range(COUNT)],
                left=path(1,[(0,0),(0,0),(-1,0),(-1,0),(-1,0),(-2,0),(-2,0),(-3,0),(-3,0),(-3,0)]),
                turn=path(2,turn),
                xwrap=path(2,[(x,0) for x in (32,32,33,34,34,34,33,32,31,31,31,0,0,0)]))


def packet_rows(tx):
    seen=set()
    for q in tx:
        if q[0]!=225 or q[2]!=2:continue
        assert q[1] in (2,4,5,10)
        start,n,expanded=unpack_from('<HHH',q,11)
        end=start+(2048 if q[1]==10 else expanded or n)
        assert not (start%64 or end%64) and 0<=start<end<=4096
        rows=set(range(start//64,end//64))
        assert not rows.intersection(seen)
        seen.update(rows)
    return seen


def run(job):
    trial,mode=job
    arm=BASE if trial=='1432' else OUT/trial
    m=Trial(arm,mode,layout(arm,mode))
    marks=[]
    def at_end(uc,addr,size,arg):
        marks.append((m.peer.generation,len(m.trace)))
    where=m.symbols['finish_obj810'] & ~1
    m.uc.hook_add(UC_HOOK_CODE,at_end,begin=where,end=where)
    results={}
    for key,frames in fixture().items():
        marks.clear()
        stats=play(m,0x84,frames)
        assert m.peer.sent==m.peer.retired
        before=dict(marks)
        cut=[i for i,q in enumerate(m.trace) if q[:2]==b'\xe1\x01']+[len(m.trace)]
        assert len(cut)==len(frames)+1
        details=[]
        for gen,(a,b) in enumerate(zip(cut,cut[1:]),1):
            tx=m.trace[a:b]
            changed=packet_rows(tx)
            assert (len(changed)==stats['trace'][gen-1][4] or
                    (stats['trace'][gen-1][2]==1 and 0<=len(changed)-stats['trace'][gen-1][4]<=8))
            early=packet_rows(m.trace[a:before[gen]]) if gen in before else set()
            maps=[q for q in tx if q[0]==225 and q[2]==2]
            wire=sum(len(q) for q in maps)
            assert wire==stats['trace'][gen-1][0]
            details.append([wire,len(changed),len(early),len(maps),int.from_bytes(maps[0][11:13],'little')//64 if maps else None])
        results[key]=dict(frames=len(frames),image_sha256=stats['pixels_sha256'],
                          warm_B=stats['warm_map_bytes'],warm_packets=stats['warm_map_packets'],
                          terminal_hooks=len(before),warm_early_rows=sum(r[2] for r in details[2:]),
                          trace_sha256=sha256(b''.join(m.trace)).hexdigest(),details=details)
        print('PASS',trial,mode,key,results[key]['warm_B'],results[key]['warm_early_rows'],len(before),flush=True)
    (OUT/f'scroll-{trial}-{mode}.json').write_text(json.dumps(results,indent=2)+'\n')
    return results


def main():
    jobs=[(name,mode) for name in ('1432',*TRIALS,'whole','shared') for mode in MODES]
    with ProcessPoolExecutor(4) as pool:
        data=dict(zip(jobs,pool.map(run,jobs),strict=True))
    for (trial,mode),tests in data.items():
        assert tests==data[trial,'debug']
        for key,stats in tests.items():
            assert stats['image_sha256']==data['1432','debug'][key]['image_sha256']
    summary={name:tests for (name,mode),tests in data.items() if mode=='debug'}
    (OUT/'scroll-shared.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':
    main()
