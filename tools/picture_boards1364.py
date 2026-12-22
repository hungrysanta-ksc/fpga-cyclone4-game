# SPDX-License-Identifier: MIT
"""Compare old and shared-board rasters, ARM plans and 65816 acknowledgements."""
import sys,json,shutil
from check_boards1364 import OUT,TREE,BASE,GAMES,CARTS,SCENES,rom,prior,cd,mm
from prepare_boards1364 import CDX,S1
from play_boards1329 import CAP,YOSHI
from play_boards1343 import CAP as CD_CAP,chip
from consumer_galaga1310 import run
from compare_cart120 import render
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields

def ack(arm,board,source,scene,edition,folder,mode,chip_id):
    layout=Machine(arm/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    parts=fields(scene,OUT=source,edition=edition)
    stats=run(arm,mode,[blocks(parts,generation=i) for i in (1,2,3)],layout,folder,
              board=chip_id,sink=board/'sink-program.hex')
    assert all(r['packets'] and 'seal' in r['clocks'] for r in stats)
    lines=(folder/'events').read_text().splitlines()
    final=[list(map(int,line.split()[1:])) for line in lines if line.startswith('final ')]
    assert [g for t,l,g in final]==[1,2,3] and all(225<=l<=261 for t,l,g in final)
    return dict(final=final,packets=[item['packets'] for item in stats])

def compare(arm,root,key):
    k='dream' if key=='title' else SCENES[key]
    serial=k in mm.GAMES
    ed=1329 if serial else 1343
    name,crc=GAMES[k]
    cart=CARTS[name] if serial else chip(k)
    live=root/'gameplay'
    ref=prior(k)
    target=live/'following'/(key+'.png')
    target.parent.mkdir(exist_ok=True)
    src=(YOSHI if k=='yoshi' else CAP) if serial else CD_CAP
    shutil.copyfile(src/'following'/target.name,target)
    pins=key+'-pins.txt'
    assert (live/pins).read_bytes()==(ref/pins).read_bytes(),key
    if key!='title':
        assert (root/(key+'-gameplay.bin')).read_bytes()==(ref/(key+'-gameplay.bin')).read_bytes()
    pattern=rom(k).read_bytes()[16+(1<<cart[1]):]
    picture=render(live,key,ed,arm,{name:cart},(name,crc),pattern)
    print(key,picture['status'],picture.get('reference_diff'),flush=True)
    assert picture['status'] in ('match','reference_diff')
    assert picture['reference_diff']==(7628 if k=='simon' else 0)
    assert picture['plans']['debug']==picture['plans']['release']
    assert all(p['reconstructed_pixels']==57344 and not p['reconstructed_mismatches'] for p in picture['plans'].values())
    result=dict(picture=picture,identical_pins=True,ack={})
    for mode in ('debug','release'):
        d=root/'cpu'/key
        old=ack(BASE,S1 if serial else CDX,ref,key,ed,d/(mode+'-old'),mode,cart[0])
        new=ack(arm,root/TREE,live,key,ed,d/(mode+'-new'),mode,cart[0])
        result['ack'][mode]=dict(old=old,new=new)
        assert old==new,(key,mode,old,new)
    (arm/(key+'-picture.json')).write_text(json.dumps(result,indent=2))

if __name__=='__main__':
    for key in sys.argv[3:] or [*SCENES,'title']:
        compare(OUT/sys.argv[1],OUT/sys.argv[2],key)
