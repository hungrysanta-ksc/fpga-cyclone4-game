# SPDX-License-Identifier: MIT
"""Feed real restored PPU captures into both ARM variants and compare scroll layout."""
import json,sys,struct
from unittest.mock import patch
from prepare_cart1446 import ARM,BASE,GAMES,OUT,MODES,rom
from test_cart1445 import CARTS,folder as old
import replay_fps1432 as cpu
from replay_fps1444 import scroll_rows
from itertools import groupby
from collections import Counter

def frame(name):
    k=name[:3]
    root=old(k) if name==k else OUT/'captures'/name
    parts=cpu.fields(k,OUT=root,edition=1445)
    assert len(parts[1])==224 and len(parts[4])==224
    seed=(root/(k+'-gameplay.bin')).read_bytes()
    pattern=seed[1800:1800+8192] if k=='lag' else rom(k).read_bytes()[16+(1<<CARTS[k][1]):]
    pix=bytes(int(color,16) for _,_,y,x,color in map(bytes.split,(root/f'{k}-pins.txt').read_bytes().splitlines())
              if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pix)==57344
    return parts,pattern,pix

def stats(parts):
    cells,rows,obj,exceptions,raster,pal,_,raw=parts
    rows_by_tile=[rows[i] for i in range(0,224,8)]
    return dict(lengths=list(map(len,parts)),masks=dict(Counter((r>>36)&255 for r in raster)),
                raw=[y for y,r in enumerate(raster) if r>>49&1],fine_x=dict(Counter((r>>30)&7 for r in raster)),
                fine_y=dict(Counter((v-i)&7 for i,v in enumerate(rows))),
                rows=rows_by_tile)

def examine(name,build=BASE,mode='release'):
    k=name[:3]
    f=frame(name)
    info=stats(f[0])
    print(name,info,flush=True)
    runner=cpu.Trial(build,mode,cpu.layout(build,mode))
    convert,encode=cpu.picture,cpu.video.blocks
    results=[]
    late=[]
    def compare(parts,bank,scroll,oam,count):
        coords=scroll_rows(scroll)
        normal=[(i,p) for i,p in enumerate(coords) if i not in info['raw'] and ((parts[4][i]>>36)&8)]
        pos=[(i[0][0],i[-1][0],list(c)) for c,g in groupby(normal,lambda r:r[1]) for i in [list(g)]]
        print(mode,'scroll',len(pos),pos[:15],flush=True)
        result=convert(parts,bank,scroll,oam,count)
        if not results:
            # Inject one missed HDMA write. All subsequent commands still fire.
            at=y=0
            while scroll[at]:
                if y and coords[y]!=coords[y-1]:
                    held=bytearray(scroll)
                    x,v=coords[y-1]
                    struct.pack_into('<HH',held,at+1,x,(v-1)&1023)
                    altered=convert(parts,bank,held,oam,count)
                    diff=[i//256 for i,(a,b) in enumerate(zip(result,altered)) if a!=b]
                    late.append(dict(y=y,pixels=len(diff),lines=len(set(diff))))
                y+=scroll[at]
                at+=5
        results.append(dict(runs=pos))
        return result
    def blocks(parts,generation):
        return encode(parts,wide=k=='jbr',generation=generation)
    with patch.object(cpu,'picture',compare),patch.object(cpu.video,'blocks',blocks):
        data=cpu.play(runner,GAMES[k][0],[f]*4,mark_unchanged=False,
                      dirty_pages=[255,0,0,0] if k=='lag' else None)
    assert results[0]==results[-1]
    return dict(stats=info,missed=late,scroll=results[-1],sha=data['pixels_sha256'],warm=data['trace'][-1])

if __name__=='__main__':
    for name in sys.argv[1:]:
        if name=='new':continue
        arms={'1445':BASE}
        if 'new' in sys.argv:arms['1446']=ARM
        out={}
        for label,build in arms.items():
            runs=[examine(name,build,m) for m in (MODES if 'new' in sys.argv else ['release'])]
            assert all(x==runs[0] for x in runs)
            out[label]=runs[0]
        assert len(set(v['sha'] for v in out.values()))==1
        (OUT/(name+'-plan.json')).write_text(json.dumps(out,indent=2)+'\n')
