# SPDX-License-Identifier: MIT
"""Run the linked preflight on valid and overloaded sprite spans."""
from verify_fps1394 import layout,ref,BASE,OUT
from random import Random
import struct,json,sys

def check(root):
    rng=Random(1392)
    trials=[]
    for n in (16,17,31,32,33,64,128):
        for y in (-7,-1,0,7,8,216,223):
            for palettes in (1,2):
                trials.append((palettes,[y]*n))
    for i in range(128):
        y=rng.randrange(0,190)
        trials.append((1+i%2,[rng.randrange(y,y+32) if i&2 else rng.randrange(-7,224) for _ in range(rng.randrange(33,129))]))
    results=[]
    for fw,mode in ((BASE,'debug'),(root,'debug'),(root,'release')):
        l=layout(fw,mode)
        r=ref.Replay(fw,mode,l)
        r.start()
        q=l['nes_native165']
        addr=0x20010000
        codes=[]
        for palettes,ys in trials:
            frame=bytearray(q['size'])
            struct.pack_into('<6H',frame,q['counts'],33,224,len(ys),0,224,32*palettes)
            for y in range(224):
                struct.pack_into('<Q',frame,q['raster']+8*y,(1<<40)|((y%palettes)<<44))
            for i,y in enumerate(ys):
                mask=sum(1<<j for j in range(8) if 0<=y+j<224)
                struct.pack_into('<Q',frame,q['objects']+8*i,((y&511)<<13)|(mask<<38))
            r.uc.mem_write(addr,bytes(frame))
            r.call('nes_native913_classify',[addr])
            codes.append(r.uc.mem_read(addr+q['obj_check913'],1)[0])
        assert set(codes)=={1,2}
        results.append(codes)
    assert results[0]==results[1]==results[2]
    stats=dict(total=len(trials),admit=results[0].count(1),over=results[0].count(2))
    print(stats)
    (root/'depth.json').write_text(json.dumps(stats))
if __name__=='__main__':check(OUT/sys.argv[1])
