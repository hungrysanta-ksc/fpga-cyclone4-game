# SPDX-License-Identifier: MIT
"""Replay Galaga's stable scroll on both sides of the attract-mode screen switch."""
from pathlib import Path
from arm_galaga1304 import baseline,Rotating,collect,fields,ROOT as old,link as previous,frames,np
from pixels_galaga1303 import Image,io
from test_galaga1302 import ref,rom
from stage_nes_slots1306 import ROOT,link
import json,sys

def pictures():
    if not (ROOT/'original.trace').exists():
        ref.run_script('original',rom('galaga'),'galaga1306',ROOT,disable_db=True)
    parts=fields('galaga',OUT=old,edition=1303)
    y,x=np.indices((28,33))
    x=(x-1)%32
    with (ROOT/'original.trace').open('rb') as f:
        for i,c,m,o in list(frames())[900:1800]:
            j,c2,m2,t,n=map(int,f.readline().split())
            nt=np.frombuffer(f.read(2048),np.uint8).reshape(2,1024)
            assert (j,c2,m2,f.read(256))==(i,c,m,o)
            p=np.frombuffer(f.read(32),np.uint8)
            im=np.asarray(Image.open(io.BytesIO(f.read(n))).convert('RGB')).astype(int)
            # PPUMASK changes during the switch. Do not infer a whole
            # visible raster from either of the two end-frame snapshots.
            if i in (1001,1002):
                assert m==0
                continue
            assert m==30 and (t,c)==((927,176) if i<=1000 else (3007,178))
            row=y-1 if i<=1000 else y
            page=(row>=0).astype(int) if i<=1000 else 0
            row=row%30
            attr=(nt[page,960+(row//4)*8+x//4]>>((row&2)*2+(x&2)))&3
            parts[0]=(nt[page,32*row+x].astype(int)+256+(attr<<14)).ravel().tolist()
            parts[5]=p.tolist()
            parts[2]=collect(c,m,o,True)[2]
            yield i,parts.copy(),im[8:232] @ [65536,256,1]
        assert not f.read()

def pixels(trial='trial06',modes=('debug','release')):
    results={}
    for mode in modes:
        r=baseline.Run(link(trial),mode)
        r.model=Rotating()
        for i,parts,refpic in pictures():
            r.step(i,parts,refpic)
        assert len(r.counts)==898
        results[mode]=dict(pixels=len(r.counts)*57344,obj20_25=sum(r.counts[298:598]),
                           obj20_30=sum(r.counts[298:]),count=len(r.counts))
        print(mode,results[mode],flush=True)
    if len(modes)==2:
        assert results['debug']==results['release']
        (ROOT/trial/'pixels.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':pixels(*sys.argv[1:])
