# SPDX-License-Identifier: MIT
"""Check captured pixels against both the NES reference and the linked ARM output."""
from test_boards1350 import OUT,PRIOR,TREE,rom,CARTS
from play_boards1349 import SCENES,GAMES,SAVE
from plan_cart1106 import fields,execute
from compare_cart120 import render,compare_picture
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
import sys,shutil,json


def scene(core,k):
    game=SCENES.get(k,'tmnt')
    cfg=GAMES[game]
    old=k in SCENES
    src=PRIOR/'trial01/following'/(k+'.png') if old else OUT/'capture'/f'tmnt{int(k[4:])+1}.png'
    (core/'following').mkdir(exist_ok=True)
    shutil.copyfile(src,core/'following'/(k+'.png'))
    raw=rom(game).read_bytes()
    return cfg,raw[16+(1<<CARTS[cfg[0]][1]):]


def picture(arm,core,k):
    cfg,pattern=scene(core,k)
    result=render(core,k,1350,arm,CARTS,cfg,pattern)
    print(k,result['status'],result.get('reference_diff'),result.get('plans',{}).get('debug'),flush=True)
    return result


def consume(arm,core,keys):
    parts=[fields(k,OUT=core,edition=1350) for k in keys]
    ack={}
    for mode in ('debug','release'):
        layout=Machine(arm/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        stream=[blocks(p,generation=g,wide=False) for g,p in enumerate(parts,1)]
        directory=core/'cpu'/keys[0]/mode
        tests=run(arm,mode,stream,layout,directory,board=0xa2,sink=core/TREE/'sink-program.hex')
        assert all(t['packets'] and 'seal' in t['clocks'] for t in tests)
        final=[list(map(int,s.split()[1:])) for s in (directory/'events').read_text().splitlines() if s.startswith('final ')]
        assert [r[2] for r in final]==[1,2,3] and all(225<=r[1]<=261 for r in final)
        ack[mode]=dict(keys=keys,final=final,packets=[t['packets'] for t in tests])
    (core/('cpu-'+keys[0]+'.json')).write_text(json.dumps(ack,indent=2))


if __name__=='__main__':
    arm,core=[OUT/x for x in sys.argv[1:3]]
    for k in sys.argv[3:]:
        if k.startswith('cpu:'):consume(arm,core,k[4:].split(','))
        else:picture(arm,core,k)
