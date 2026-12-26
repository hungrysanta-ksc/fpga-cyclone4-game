# SPDX-License-Identifier: MIT
"""Reconstruct five extra MXR pin captures from both firmware links."""
from verify_fps1378 import ref,inspect,OUT,BASE,patch,sys,json

from hashlib import sha256
from measure_fps1370 import schedule

def trial(root,key,mode):
    path=ref.SRC
    pixels=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(path/(key+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    image=bytearray(ref.rom('kuro').read_bytes()[16+2**19:]*2)
    image[:4096]=ref.pattern(key)
    screens={}
    diff=[]
    r=ref.execute(root,mode,'kuro',ref.part(key),CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=inspect({'kuro':pixels},image,explicit_alt=True,differences=diff,reconstructed=screens))
    assert r['valid'] and r['reconstructed_pixels']==57344
    r['screen']=sha256(screens['kuro']).hexdigest()
    r['rows']=sorted(set(y for x,y in diff))
    return r

def samples(root):
    rows={}
    with patch.object(ref,'SRC',OUT/'sample/wide1'):
        for n in (2955,2940,2910,2895,2880):
            key='u'+str(n)
            schedule(ref.SRC,key)
            row=rows[key]={}
            for mode in ('debug','release'):
                row[mode]=trial(root,key,mode)
            row['previous']=trial(BASE,key,'debug')
            assert row['debug']==row['release']
            print(key,row['debug']['reconstructed_mismatches'],row['debug']['rows'],row['previous']['reconstructed_mismatches'],row['debug']['raw_output'],flush=True)
            assert row['debug']['screen']==row['previous']['screen']
    (root/'samples.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':samples(OUT/sys.argv[1])
