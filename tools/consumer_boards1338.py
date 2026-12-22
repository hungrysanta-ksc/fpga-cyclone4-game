# SPDX-License-Identifier: MIT
"""Replay MMC5 ARM E1 queues with each embedded 65816 program. Tile data is a fixture."""
import json,sys
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields
from prepare_boards1338 import OUT,TREE,LARGE,SMALL
from play_boards1338 import SCENES,GAMES,CARTS


def compare(arm,root,game):
    name=GAMES[game][0]
    board=CARTS[name][0]
    key=next(k for k,g in SCENES.items() if game==g)
    # Two cold pages, followed by the alternate-bank update on the same scene.
    parts=fields(key,OUT=root,edition=1338)
    results={}
    for mode in ('debug','release'):
        layout=Machine(arm/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        for profile,base in [('unified',root/TREE),('legacy',SMALL if name=='m5s' else LARGE)]:
            trial=mode+'-'+profile
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            results[trial]=run(arm,mode,stream,layout,root/'cpu'/game/trial,
                               board=board,sink=base/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in results[trial])
    assert len({tuple(r['packets'] for r in stats) for stats in results.values()})==1
    (root/(game+'-cpu.json')).write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    for game in sys.argv[3:] or GAMES:compare(OUT/sys.argv[1],OUT/sys.argv[2],game)
