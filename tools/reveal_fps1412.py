# SPDX-License-Identifier: MIT
"""Five display intervals, starting two generations before the CHR switch.
Includes two color frames. A repeated u863 is deliberate to exercise both banks.
"""
import json,sys
from itertools import product
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from grid_fps1412 import OUT,chain
from test_fps1398 import state as old
from capture_fps1411 import state as new
from plan_cart1106 import fields
from verify_fps1411 import ref
from arm_fps1412 import LAST,BASE
import capture_fps1379 as fade,capture_fps1412 as move
from verify_fps1380 import inspect
from functools import lru_cache

groups={863:[844,844,849,851,858,863,863],1599:[1579,1579,1583,1585,1594,1598,1599],
        1874:[1856,1858,1860,1862,1864,1866,1874],
        1878:[1860,1862,1864,1866,1874,1876,1878],
        3049:[3041,3041,3042,3043,3047,3049,3049]}
# Separate identifiers for the visible CHR-bus replay and the NMI-only
# control. Both use the very same captured inputs and ROM request slots.
display={18740:1874,18780:1878}
def pattern(k):
    if int(k[1:])>=3000:return fade.state(k)[784:4880]
    if int(k[1:])>=1800:return move.state(k)[784:4880]
    return (new if int(k[1:])>=1590 else old)(k)[784:4880]

@lru_cache(None)
def ram_writes():
    return json.loads((chain.prev.OUT/'capture/writes.json').read_bytes())

def visible_pattern(k):
    i=int(k[1:])
    image=bytearray(pattern(k))
    for frame,address,value,clock,_ in ram_writes():
        if frame==i:
            assert 240*341<=clock<262*341
            image[address]=value
    assert image==pattern('u'+str(i+1))
    return bytes(image)

def src(k):
    base=OUT.parent
    if k=='u844':return base/'nes-window1373/trial01/wide1'
    if k in ('u849','u1579','u1583'):return base/'nes-window1393/bus/wide1'
    if k in ('u851','u1585'):return base/'nes-window1398/bus/wide1'
    if int(k[1:])>=3000:return base/'nes-window1401/bus/wide1'
    if int(k[1:])>=1800:return OUT/'return/wide1'
    return LAST/'return/wide1'

def parts(k):return fields(k,OUT=src(k),edition=1117)

def load(end):
    flow=chain.flow
    visible=end in display
    end=display.get(end,end)
    chr_source=visible_pattern if visible else pattern
    inputs=groups[end]
    keys=['u'+str(i) for i in inputs]
    wire={}
    if end==3049:
        paths=[OUT.parent/f'nes-window1401/bus/u{i}' for i in (3043,3047,3049)]
    elif end in (1874,1878):
        paths=[OUT/'return/u1878']
    else:
        paths=[OUT.parent/'nes-window1398/bus/u851',OUT.parent/'nes-window1398/bus/u1585',LAST/'return/u1599']
    for path in paths:
        wire.update(json.loads((path/'d1.json').read_bytes()))
    with patch.dict(flow.wire,wire),patch.object(flow,'parts',parts),patch.object(flow.ref,'pattern',chr_source):
        seq,_,delays=flow.frames(end,sequence=inputs)
    slots=[flow.schedule(src(k),k)[1] for k in keys]
    # Separate captures, not consecutive game frames. Invalidate the full
    # CHR RAM on any difference, and retain only byte-identical snapshots.
    changes=[list(range(32)) if pattern(a)!=pattern(b) else [] for a,b in zip(keys,keys[1:])]
    if end in (1874,1878,3049):
        writes=ram_writes()
        changes=[sorted({a>>7 for frame,a,*_ in writes if start+visible<=frame<stop+visible}) for start,stop in zip(inputs,inputs[1:])]
        for a,b,dirty in zip(keys,keys[1:],changes):
            assert {i>>7 for i,(x,y) in enumerate(zip(chr_source(a),chr_source(b))) if x!=y}<=set(dirty)
    return chain.prev.narrow(seq,changes),delays,slots,changes

def job(args):
    name,mode,end,offset=args
    with patch.object(chain,'indices',lambda e:groups[display.get(e,e)]),patch.object(chain,'load',load),patch.object(chain,'OUT',OUT):
        chain.job(args)

def pixels(root,mode,keys):
    report={}
    for key in keys:
        k='u'+str(key)
        image=bytearray(ref.rom('kuro').read_bytes()[16+2**19:]*2)
        image[:4096]=pattern(k)
        pin_dir=OUT.parent/'nes-window1373/trial01/wide1' if k=='u849' else src(k)
        p=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(pin_dir/(k+'-pins.txt')).read_bytes().splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        def rebuild(path):
            screen={}
            rec=ref.execute(path,mode,'kuro',parts(k),CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=inspect({'kuro':p},image,explicit_alt=True,reconstructed=screen))
            assert rec['valid'] and len(p)==rec['reconstructed_pixels']==57344
            return rec,screen['kuro']
        control=None
        if 1800<=key<1900:
            data=visible_pattern(k)
            if data!=image[:4096]:
                control,screen=rebuild(root)
                before,orig=rebuild(BASE)
                assert screen==orig
                image[:4096]=data
        rec,screen=rebuild(root)
        assert not rec['reconstructed_mismatches'],(k,rec)
        if control:
            rec['nmi_only_mismatches']=control['reconstructed_mismatches']
            assert rebuild(BASE)[1]==screen
        print(mode,k,rec['reconstructed_mismatches'],flush=True)
        report[k]=rec
    (root/('return-'+mode+'.json')).write_text(json.dumps(report,indent=2))

if __name__=='__main__':
    if sys.argv[1]=='pixels':
        for m in ('debug','release'):pixels(OUT/sys.argv[2],m,sorted({i for seq in groups.values() for i in seq}))
    else:
        with ProcessPoolExecutor(3) as pool:
            list(pool.map(job,product(sys.argv[1].split(','),sys.argv[2].split(','),map(int,sys.argv[3].split(',')),map(int,sys.argv[4:]))))
