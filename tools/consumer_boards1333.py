# SPDX-License-Identifier: MIT
"""Replay FME-7 ARM E1 queues with each embedded 65816 program. Tile data is a fixture."""
import json,sys
from consumer_galaga1310 import run
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields
from prepare_boards1333 import OUT,LARGE,SMALL,TREE
from play_boards1333 import SAVE,GAMES,CARTS


def compare(arm,root,core,game):
    name=GAMES[game][0]
    board=CARTS[name][0]
    key=game+str(SAVE[game])
    # Two cold pages, followed by the alternate-bank update on the same scene.
    parts=fields(key,OUT=root,edition=1333)
    results={}
    for mode in ('debug','release'):
        layout=Machine(arm/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        for profile,base in [('unified',core/TREE),('small',SMALL),('large',LARGE)]:
            trial=mode+'-'+profile
            stream=[blocks(parts,generation=g) for g in (1,2,3)]
            folder=root/'cpu'/game/trial
            if game=='bat' and base==LARGE:
                # The old Danpei program predates the independent left mask.
                # It must reject Batman's clipped scene at SEAL.
                try:
                    run(arm,mode,stream,layout,folder,board=board,sink=base/'sink-program.hex')
                except AssertionError:
                    line=(folder/'events').read_text().splitlines()[-1]
                    assert line.startswith('error ') and 'rejected packet 43 op 3 status e0' in line
                else:
                    raise AssertionError('expected the legacy clip limitation')
                continue
            results[trial]=run(arm,mode,stream,layout,folder,board=board,sink=base/'sink-program.hex')
            assert all(r['packets']>0 and 'seal' in r['clocks'] for r in results[trial])
    assert len({tuple(r['packets'] for r in stats) for stats in results.values()})==1
    (root/(game+'-cpu.json')).write_text(json.dumps(results,indent=2))


if __name__=='__main__':
    for game in sys.argv[4:] or GAMES:compare(OUT/sys.argv[1],OUT/sys.argv[2],OUT/sys.argv[3],game)
