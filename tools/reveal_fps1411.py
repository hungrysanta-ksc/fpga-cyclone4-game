# SPDX-License-Identifier: MIT
"""Five display intervals, starting two generations before the CHR switch.
Includes two color frames. A repeated u863 is deliberate to exercise both banks.
"""
import json,sys
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from grid_fps1411 import OUT,chain
from test_fps1398 import state as old
from capture_fps1411 import state as new
from plan_cart1106 import fields
from verify_fps1411 import ref
from verify_fps1380 import inspect

groups={863:[844,844,849,851,858,863,863],1599:[1579,1579,1583,1585,1594,1598,1599]}
def pattern(k):
    return (new if int(k[1:])>=1590 else old)(k)[784:4880]

def src(k):
    base=OUT.parent
    if k=='u844':return base/'nes-window1373/trial01/wide1'
    if k in ('u849','u1579','u1583'):return base/'nes-window1393/bus/wide1'
    if k in ('u851','u1585'):return base/'nes-window1398/bus/wide1'
    return OUT/'return/wide1'

def parts(k):return fields(k,OUT=src(k),edition=1117)

def load(end):
    flow=chain.flow
    inputs=groups[end]
    keys=['u'+str(i) for i in inputs]
    wire={}
    for path in (OUT.parent/'nes-window1398/bus/u851',OUT.parent/'nes-window1398/bus/u1585',OUT/'return/u1599'):
        wire.update(json.loads((path/'d1.json').read_bytes()))
    with patch.dict(flow.wire,wire),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',pattern):
        seq,_,delays=flow.frames(end,sequence=inputs)
    slots=[flow.schedule(src(k),k)[1] for k in keys]
    # Separate captures, not consecutive game frames. Invalidate the full
    # CHR RAM on any difference, and retain only byte-identical snapshots.
    changes=[list(range(32)) if pattern(a)!=pattern(b) else [] for a,b in zip(keys,keys[1:])]
    return chain.prev.narrow(seq,changes),delays,slots,changes

def job(args):
    name,mode,end,offset=args
    with patch.object(chain,'indices',lambda e:groups[e]),patch.object(chain,'load',load),patch.object(chain,'OUT',OUT):
        chain.job(args)

def pixels(root,mode,keys):
    report={}
    for key in keys:
        k='u'+str(key)
        image=bytearray(ref.rom('kuro').read_bytes()[16+2**19:]*2)
        image[:4096]=pattern(k)
        p=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(src(k)/(k+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        a=parts(k)
        print(k,'palette',a[5][:16],flush=True)
        rec=ref.execute(root,mode,'kuro',a,CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=inspect({'kuro':p},image,explicit_alt=True))
        assert rec['valid'] and len(p)==rec['reconstructed_pixels']==57344 and rec['reconstructed_mismatches']==0,rec
        report[k]=rec
    (root/('return-'+mode+'.json')).write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    if sys.argv[1]=='pixels':
        for m in ('debug','release'):pixels(OUT/sys.argv[2],m,[858,863,1594,1598,1599])
    else:
        with ProcessPoolExecutor(3) as pool:
            list(pool.map(job,product(sys.argv[1].split(','),sys.argv[2].split(','),groups,map(int,sys.argv[3:]))))
