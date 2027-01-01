# SPDX-License-Identifier: MIT
"""Compare real pin colors with ARM-generated maps, tiles and OAM."""
from rtl_fps1479 import cases,OUT,fields,rom
from check_fps1478 import q,patch,fold,sample,run
import sys,json


def frames_for(key,variant):
    src=OUT/(variant+'-'+key)
    frames=[]
    if variant=='portable':
        frames=sample('boat')[0][:4]
    else:
        status=json.loads((src/'compare.json').read_bytes())
        pattern=rom(cases[key][0]).read_bytes()[-262144:]
        for i,r in enumerate(status):
            if r['valid']!='1':continue
            p=fields(f'idle{i}',OUT=src,edition=1338)
            with (OUT/('pins-'+key)/f'idle{i}-pins.txt').open('rb') as f:
                pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,f)
                          if 8<=int(y,16)<232 and 2<=int(x,16)<258)
            assert len(pix)==57344
            frames.append((p,pattern,pix))
    return frames


def check(key,variant):
    frames=frames_for(key,variant)
    shifts=[] if variant=='old' else [sum(1 for v in p[4] if v>>15&31) for p,_,_ in frames]
    print(key,variant,len(frames),shifts,flush=True)
    if not frames:
        assert variant=='old'
        return
    ids=json.loads((OUT/'final/selectors.json').read_bytes())
    codes=[int(i) for i,b in ids.items() if b==key] if variant=='portable' else [cases[key][2][0]]
    final={}
    for code in codes:
        for mode in ['release','debug']:
            root=OUT.parent/'nes-window1478/final' if variant=='old' else OUT/'final'
            with patch.object(q.b,'fold',fold):
                report,tx,cost=run(root,mode,frames,code)
            print(code,mode,cost,report['warm_map_bytes'],report['pixels_sha256'],flush=True)
            if mode=='release':ref=report
            else:assert report==ref
            final[str(code)]=dict(pixels=report['pixels_sha256'],frames=len(frames),
                                  translated=shifts,wire=list(map(lambda row:sum(map(len,row)),tx)),
                                  warm=report['warm_map_bytes'])
    (OUT/(variant+'-'+key+'.json')).write_text(json.dumps(final,indent=2))


if __name__=='__main__':
    for k in sys.argv[2:] or cases:check(k,sys.argv[1])
