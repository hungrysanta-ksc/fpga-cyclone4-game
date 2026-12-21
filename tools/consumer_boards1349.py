# SPDX-License-Identifier: MIT
"""Replay VRC4 ARM E1 queues with each embedded 65816 program. Tile data is a fixture."""
import json,sys
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields
from prepare_boards1349 import OUT,TREE,BASE
from play_boards1349 import GAMES,CARTS,ORIG,short,SAVE,SMALL,LARGE


def compare(arm,root,game):
    key=game+str(SAVE[game])
    small=ORIG[game] is short
    name=GAMES[game][0]
    board=CARTS[name][0]
    # Two cold pages, followed by the alternate-bank update on the same scene.
    results={}
    for mode in ('debug','release'):
        for profile,base in [('unified',root/TREE),('legacy',SMALL if small else LARGE)]:
            fw,source=(arm,root) if profile=='unified' else (BASE,ORIG[game].OUT/'trial01')
            layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            parts=fields(key,OUT=source,edition=1349 if profile=="unified" else (1325 if small else 1332))
            trial=mode+'-'+profile
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            results[trial]=run(fw,mode,stream,layout,root/'cpu'/game/trial,
                               board=board,sink=base/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in results[trial])
    assert len({tuple(r['packets'] for r in stats) for stats in results.values()})==1
    (root/(game+'-cpu.json')).write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    for scene in sys.argv[3:] or GAMES:compare(OUT/sys.argv[1],OUT/sys.argv[2],scene)
