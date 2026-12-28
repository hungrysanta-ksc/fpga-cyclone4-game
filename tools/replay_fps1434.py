# SPDX-License-Identifier: MIT
"""Independent receipt encoder and two-bank replay of physical CHR writes."""
from collections import defaultdict
from functools import lru_cache
from unittest.mock import patch
from concurrent.futures import ProcessPoolExecutor
from package_fps1427 import FIRMWARE, sha
import json
import sys

from prepare_fps1434 import BASE, ARM, MODES, OUT
import replay_fps1432 as replay
from replay_fps1432 import Trial, layout, video, play


def receipt(groups, pair):
    if not groups:
        return 0x2234, 1
    first=groups[0]
    if len(set(groups))==1:
        return 0x2235, first*2
    if pair and first!=63 and set(groups)=={first,first+1}:
        return 0x2235, (64+first)*2
    dirty=sum(1<<i for i in {g//8 for g in groups})
    return 0x2234, (255^dirty)*2


@lru_cache(None)
def cases(key):
    if key=='directed':
        p,pat,_=replay.captured(2,0)
        groups=[[],[],[0],[57,58],[55,56],[0,1],[62,63],[63,0],[57,58,59],[58,57],
                [57,58,57],[1,2],[1],[30,32],[56,57],[57,58],[],[]]
        frames=[]
        for i,gs in enumerate(groups):
            b=bytearray(pat)
            for g in set(gs):
                for j in range(g*128,(g+1)*128):b[j]^=i+11
            pat=bytes(b)
            frames.append((p,pat,None))
        return frames,groups
    path=replay.ROOT if key=='pins10' else OUT/key
    count=len(list(path.glob('imur??-pins.txt')))
    writes=defaultdict(list)
    for row in (path/'dqk-writes.txt').read_bytes().splitlines():
        frame,y,at,value=row.split()
        writes[int(frame)].append(int(at,16)//128)
    with patch.object(replay,'ROOT',path):
        replay.captured.cache_clear()
        frames=[replay.captured(2,i) for i in range(count)]
        replay.captured.cache_clear()
    return frames,[writes[i] for i in range(count)]


def replay_case(job):
    mode,key,board=job
    frames,groups=cases(key)
    original=video.blocks
    results={}
    for variant,arm,pair in [('1433',BASE,False),('compat',ARM,False),('1434',ARM,True)]:
        def encode(data,generation):
            blocks=original(data,generation=generation)
            gs=groups[generation-1]
            if gs:
                version,flags=receipt(gs,pair)
                hdr=bytearray(blocks[0])
                assert hdr[4:6]==b'\x22\x34' and not hdr[11]&0xf8
                hdr[4:6]=version.to_bytes(2,'big')
                hdr[10]|=flags>>5
                hdr[11]|=(flags<<3)&255
                blocks[0]=bytes(hdr)
            return blocks
        m=Trial(arm,mode,layout(arm,mode))
        with patch.object(video,'blocks',encode):
            report=play(m,board,frames)
        tx=m.trace
        cuts=[i for i,q in enumerate(tx) if q[:2]==b'\xe1\x01']+[len(tx)]
        assert len(cuts)==len(frames)+1
        rows=[]
        bulk=[]
        for a,b in zip(cuts,cuts[1:]):
            tiles=video.decode(tx[a:b])
            obj=sum(k[0] for k in tiles)
            bulk.append(sum(q[:2]==b'\xe1\x07' for q in tx[a:b]))
            rows.append([len(tiles)-obj,obj,16*(len(tiles)+obj),sum(len(q) for q in tx[a:b] if q[0]==233)])
        results[variant]=dict(pixels=report['pixels_sha256'],tiles=rows,frames=len(rows),
                              warm_bulk_packets=sum(bulk[2:]),warm_tile_B=sum(q[2] for q in rows[2:]),warm_E9_B=sum(q[3] for q in rows[2:]))
    assert len({v['pixels'] for v in results.values()})==1
    assert results['1433']['tiles']==results['compat']['tiles']
    print(mode,key,hex(board),[(k,v['warm_tile_B']) for k,v in results.items()],flush=True)
    return results


if __name__=='__main__':
    for key in sys.argv[1:]:
        jobs=[(m,key,b) for m in MODES for b in ([0x84,0xb5] if key=='directed' else [0x84])]
        with ProcessPoolExecutor(4) as pool:
            runs=list(pool.map(replay_case,jobs))
        assert all(r==runs[0] for r in runs)
        assert runs[0]['1434']['warm_tile_B']<runs[0]['1433']['warm_tile_B']
        result=runs[0]
        result['firmware']={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES}
        (OUT/(key+'.json')).write_text(json.dumps(result,indent=2)+'\n')
