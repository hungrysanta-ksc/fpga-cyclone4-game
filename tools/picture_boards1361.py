# SPDX-License-Identifier: MIT
"""Check PPU alignment, ARM reconstruction and final 65816 acknowledgment separately."""
from check_boards1361 import *
from plan_cart1106 import fields
from compare_cart120 import render
from cross_boards1356 import origin
from consumer_galaga1310 import run as consume
from wire_galaga1304 import Machine,palette,blocks

def picture(arm,root,k):
    star=k in ('star','field','npc')
    key='star' if star else k
    name,crc=ALL[key]
    chip,p,c,_=CARTS[name]
    if star:
        reference=OUT/(k+'next')/'star.png'
    else:
        cap=origin(k).CAP
        reference=(cap/'extra' if k=='cup' else cap)/'following'/(k+'.png')
    (root/'following').mkdir(exist_ok=True)
    shutil.copyfile(reference,root/'following'/(k+'.png'))
    raw=rom(key).read_bytes()
    pic=render(root,k,1361,arm,CARTS,(name,crc),raw[16+(1<<p):])
    print(k,pic,flush=True)
    parts=fields(k,OUT=root,edition=1361)
    if not star:
        assert parts==fields(k,OUT=PROBES/'nes-window1356/trial01',edition=1347)
    assert pic['reference_diff']==(7 if k=='kirby' else 0)
    for v in pic['plans'].values():
        assert v['valid'] and v['plans'] and not v['reconstructed_mismatches']
    assert pic['plans']['debug']==pic['plans']['release']
    extra={}
    if star:
        scan=[[] for _ in range(224)]
        for l in (root/(k+'-pins.txt')).read_bytes().splitlines():
            _,_,y,x,color=l.split()
            if 8<=int(y,16)<232 and 2<=int(x,16)<=257:scan[int(y,16)-8].append(int(color,16))
        extra['white']=sum(row.count(0x30) for row in scan[:64])
        if k!='field':assert extra['white']>900
        for y,d in enumerate(parts[4]):
            if d>>49&1:
                x=(d>>50&7)*256
                assert parts[7][x:x+256]==scan[y]
            elif (d>>36)&255==0:
                assert scan[y]==[parts[5][((d>>44)&31)*32]]*256
    ack={}
    for mode in ('debug','release'):
        for tag,fw,tree in [('prior',BASE,H if star else M),('merged',arm,root/TREE)]:
            layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            trial=mode+'-'+tag
            out=consume(fw,mode,stream,layout,root/'cpu'/k/trial,board=chip,sink=tree/'sink-program.hex')
            assert len(out)==3 and all(r['packets'] and 'seal' in r['clocks'] for r in out)
            ack[trial]=[r['final'] for r in out]
        print(mode,k,ack[mode+'-prior'],ack[mode+'-merged'],flush=True)
        assert all(abs(a-b)<1000 for a,b in zip(ack[mode+'-prior'],ack[mode+'-merged']))
    (arm/(k+'-picture.json')).write_text(json.dumps(dict(picture=pic,ack=ack,**extra),indent=2))

if __name__=='__main__':
    for k in sys.argv[3:]:picture(OUT/sys.argv[1],OUT/sys.argv[2],k)
