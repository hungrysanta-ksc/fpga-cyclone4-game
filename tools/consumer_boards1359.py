# SPDX-License-Identifier: MIT
"""Replay MMC5 ARM E1 queues with each embedded 65816 program. Tile data is a fixture."""
import json,sys
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from prepare_boards1359 import OUT,TREE,BASE,E,M
from play_boards1359 import GAMES,CARTS,SCENES,rom


def compare(arm,root,key):
    game=SCENES[key]
    name=GAMES[game][0]
    board=CARTS[name][0]
    parts=fields(key,OUT=root,edition=1359)
    pattern=rom(game).read_bytes()[16+(1<<CARTS[name][1]):]
    pins=(root/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines())
                 if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    geometry={0x90:'ex5w',0xb7:'m5z',0x9c:'ex5s'}[board]
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        plans[mode]=execute(arm,mode,key,parts,CARTS={geometry:CARTS[name]},
                            GAMES={key:(geometry,GAMES[game][1])},inspect_frame=hook)
    print(key,plans,flush=True)
    assert plans['debug']==plans['release'] and plans['debug']['valid'] and plans['debug']['plans']
    assert not plans['debug']['reconstructed_mismatches']
    (root/(game+'-plans.json')).write_text(json.dumps(plans,indent=2))
    # Two cold pages, followed by the alternate-bank update on the same scene.
    results={}
    for mode in ('debug','release'):
        for profile,base in [('unified',root/TREE),('legacy',E if board==0x90 else M)]:
            fw=arm if profile=='unified' else BASE
            layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            trial=mode+'-'+profile
            stream=[blocks(parts,wide=True,generation=g) for g in (1,2,3)]
            results[trial]=run(fw,mode,stream,layout,root/'cpu'/game/trial,
                               board=board,sink=base/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in results[trial])
    assert len({tuple(r['packets'] for r in stats) for stats in results.values()})==1
    for mode in ('debug','release'):
        assert [r['final'] for r in results[mode+'-unified']]==[r['final'] for r in results[mode+'-legacy']]
    print('PASS consumer',key,flush=True)
    (root/(game+'-cpu.json')).write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    for scene in sys.argv[3:] or SCENES:compare(OUT/sys.argv[1],OUT/sys.argv[2],scene)
