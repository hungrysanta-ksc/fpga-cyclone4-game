# SPDX-License-Identifier: MIT
"""Replay mapper 2/7 ARM E1 queues with each embedded 65816 program. Tile data is a fixture."""
import json,sys
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields
from prepare_boards1344 import OUT,TREE,AU,AXU,BASE
from play_boards1344 import GAMES,CARTS,SCENES,au,family


def compare(arm,root,game):
    name=GAMES[game][0]
    board=CARTS[name][0]
    key=next(k for k,v in SCENES.items() if v==game)
    # Two cold pages, followed by the alternate-bank update on the same scene.
    results={}
    # Use the preserved acquisition to run both clients on the very same
    # blocks. Packaging requires field-by-field equality to the new capture.
    source=family(game).OUT/'trial01'
    parts=fields(key,OUT=source,edition=1328 if game in au.GAMES else 1340)
    for mode in ('debug','release'):
        pairs=[('unified',arm,root/TREE),('legacy',BASE,AU if game in au.GAMES else AXU)]
        if game in au.GAMES:
            pairs.append(('old-fw-new-sink',BASE,root/TREE))
        for profile,fw,base in pairs:
            layout=Machine(fw/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
            trial=mode+'-'+profile
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            results[trial]=run(fw,mode,stream,layout,root/'cpu'/game/trial,
                               board=board,sink=base/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in results[trial])
    assert len({tuple(r['packets'] for r in stats) for stats in results.values()})==1
    (root/(game+'-cpu.json')).write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    for game in sys.argv[3:] or GAMES:compare(OUT/sys.argv[1],OUT/sys.argv[2],game)
