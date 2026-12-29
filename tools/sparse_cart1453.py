# SPDX-License-Identifier: MIT
"""Warm partial projection, 16-bit hash collisions, fallback and real upper-page writes."""
import json
from unittest.mock import patch
from prepare_cart1453 import BASE,ARM,OUT,MODES
from town1453_fold import literal
import town1452_arm as worker
import town1452_dirty as dirty


def compare():
    (data,pattern,pixels),_=worker.load('ref')
    tags={x&16383 for x in data[0]}
    other=sorted(set(i for i in range(1,len(pattern)//16) if i not in tags))
    keys=sorted(tags)
    # Every new tag shares a lookup bucket with an existing one.
    pairs=[]
    for old in keys:
        for new in other:
            if ((old^(old>>8)^new^(new>>8))&255)==0:
                if any(new==t for _,t in pairs):continue
                pairs.append((old,new))
                break
        if len(pairs)==60:break
    assert len(pairs)==60
    frames=[]
    for low,high in [(0,0),(0,0),(0,1),(0,1),(1,25),(1,25),(25,50),(25,50),(0,0),(0,0)]:
        repl=dict(pairs[low:high])
        d=list(data)
        d[0]=[(cell&0xc000) | repl.get(cell&16383,cell&16383) for cell in data[0]]
        frames.append((d,pattern,None if repl else pixels))
    blocks=[worker.cpu.video.blocks(f[0],generation=i+1) for i,f in enumerate(frames)]
    result={}
    with patch.object(worker,'rebind',literal):
        for build in BASE,ARM:
            for mode in MODES:
                r=worker.bench(build,mode,frames,blocks,True,True)
                proof=dict(pixels_sha256=r['pixels_sha256'],tiles=[q['tiles'] for q in r['traffic']])
                assert result.setdefault(build.name,proof)==proof
                assert proof==result[BASE.name]
    return result


if __name__=='__main__':
    data=compare()
    print('PASS directory collisions',data)
    (OUT/'sparse.json').write_text(json.dumps(data))
    with patch.object(worker,'OUT',OUT/'town'):
        dirty.run('candidate')
