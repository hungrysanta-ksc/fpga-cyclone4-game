# SPDX-License-Identifier: MIT
"""Replay identical pictures while cycling more than 128 OBJ tags across both banks."""
from check_fps1480 import frames,BASE,OUT,patch,q,fold,run,cases
import sys,json

def cycle(key):
    parts,rom,expected=frames(key)[0]
    assert len(rom)==262144
    images=[]
    pattern=bytearray(rom)
    tags={v&16383 for v in parts[0]}
    free=iter(x for x in range(1024,8192) if x not in tags)
    for _ in range(4 if key=='pressure' else 8):
        p=list(parts)
        p[2]=[]
        mapping={}
        for value in parts[2]:
            original=(value&8191)|((value>>36)&8192)
            if original not in mapping:
                tag=mapping[original]=next(free)
                pattern[tag*16:tag*16+16]=rom[original*16:original*16+16]
            p[2].append((value&~(8191|(1<<49)))|mapping[original])
        images.append(p)
    return [(p,bytes(pattern),expected) for p in images]

def check(key,trial):
    path=OUT/trial
    sequence=cycle(key)
    result={}
    for root,mode in [(BASE/'final','release'),(path,'release'),(path,'debug')]:
        with patch.object(q.b,'fold',fold):
            data,tx,cost=run(root,mode,sequence*2,cases[key][2][0] if key in cases else 162)
        counts=[t['obj_tiles'] for t in data['tiles']]
        name='old' if root!=path else mode
        result[name]=dict(tiles=counts,repeat=sum(counts[len(sequence):]),thumb=cost,pixels=data['pixels_sha256'])
        print(key,name,counts,flush=True)
    assert len({d['pixels'] for d in result.values()})==1
    assert result['release']['tiles']==result['debug']['tiles']
    assert result['release']['repeat']<result['old']['repeat']
    (path/('banks-'+key+'.json')).write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    for key in sys.argv[2:]:check(key,sys.argv[1])
