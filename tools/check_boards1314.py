"""Compare PPU pins, reference RGB and linked ARM reconstruction."""
import shutil
import sys
from test_boards1314 import OUT,PRIOR
from test_boards1312 import rom,CARTS,GAMES
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans


def patch_check(inspect):
    def attach(key,m,writer,out,video):
        finish=inspect(key,m,writer,out,video)
        def verify(scroll,geometry):
            # Read the linked planner's actual mode, layer and 8bpp CHR
            # tables. Don't substitute the input pixels for its raw output.
            chrdata=m.u.mem_read(out,2048)
            raw=[]
            raster=geometry[2]
            mask=[bool(r>>49&1) for r in raster]
            for table in range(3):
                t=m.u.mem_read(out+2048+table*81,81)
                rows=[]
                for i in range(0,80,5):
                    if not t[i]:break
                    assert t[i]<=127
                    rows.extend([t[i+1]]*t[i])
                assert rows==[int(on)*3 if table<2 else (1 if on else 17) for on in mask]
            for y,r in enumerate(raster):
                if not mask[y]:continue
                slot=r>>50&7
                assert scroll[y][0]==0 and (scroll[y][1]+y+1)&255==slot
                assert slot*256==len(raw)
                for x in range(256):
                    off=(x>>3)*64+slot*2
                    c=sum(((chrdata[off+(p//2)*16+(p%2)]>>(7-x%8))&1)<<p for p in range(8))
                    assert 64<=c<128
                    raw.append(c-64)
            assert raw==geometry[-1] and len(raw)==1792
            return dict(finish(scroll,geometry[:-1]+[raw]),verified_raw_pixels=len(raw))
        return verify
    return attach


def frame(core,arm,key):
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(OUT/f'f{int(key[1:])+1}.png',core/f'following/{key}.png')
    n,diff=compare_picture(core,key)
    print(key,n,len(diff),diff[:3],flush=True)
    assert len(diff)=={'f480':1,'f530':5,'f830':7}[key]
    assert all(215<=x<=225 and 128<=y<=134 for x,y,_,_ in diff)
    pins=(core/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert n==len(pixels)==57344
    parts=fields(key,OUT=core,edition=1314)
    print(list(map(len,parts)))
    plans={}
    if parts[0]:
        for mode in ('debug','release'):
            hook=inspect_plans({key:pixels},rom('dec').read_bytes()[262160:],explicit_alt=True)
            plans[mode]=execute(arm,mode,key,parts,CARTS=CARTS,GAMES={key:GAMES['dec']},inspect_frame=patch_check(hook))
            print(mode,plans[mode],flush=True)
    return dict(pixels=n,mesen_diff=len(diff),arm=plans)


if __name__=='__main__':
    for key in sys.argv[3:]:
        frame(OUT/sys.argv[1],PRIOR/'trial03' if sys.argv[2]=='prior' else OUT/sys.argv[2],key)
