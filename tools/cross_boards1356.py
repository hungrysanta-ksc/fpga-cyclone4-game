# SPDX-License-Identifier: MIT
"""Cross-consume both prior streams before selecting the independent mask sink."""
import json,sys
from prepare_boards1311 import PROBES
from consumer_galaga1310 import run as consume
from wire_galaga1304 import Machine,palette,blocks
from plan_cart1106 import fields
import play_boards1335 as eq
import play_boards1347 as mc
OUT=PROBES/'nes-window1356'
BASE=PROBES/'nes-window1355/arm01'
E=eq.OUT/'trial05/fit/inputs'
M=mc.OUT/'trial01/fit/inputs'
CARTS={**mc.CARTS,**eq.CARTS}
GAMES={**mc.GAMES,**eq.GAMES}
SAMPLES=['kirby','adv','cup','usa','gargoyle']


def origin(key):
    return mc if key in mc.GAMES else eq


def replay(key,link,mode,tree,dest,source,edition):
    layout=Machine(link/mode/'link/src',palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    parts=fields(key,OUT=source,edition=edition)
    assert parts[0] or any(parts)
    stream=[blocks(parts,generation=g) for g in (1,2,3)]
    result=consume(link,mode,stream,layout,dest,board=CARTS[GAMES[key][0]][0],sink=tree/'sink-program.hex')
    assert len(result)==3 and all(r['packets']>0 and 'seal' in r['clocks'] for r in result)
    return [r['final'] for r in result]


if __name__=='__main__':
    checks={}
    for key in SAMPLES+['cap','lickle']:
        src=eq.OUT/'trial05/extra' if key=='cup' else origin(key).OUT/'trial01'
        checks[key]={}
        for tag,tree in [('mc3',M),('m4eq',E)]:
            clocks=replay(key,BASE,'release',tree,OUT/'cross'/key/tag,src,1347 if key in mc.GAMES else 1335)
            checks[key][tag]=clocks
            print(key,tag,clocks,flush=True)
    (OUT/'cross.json').write_text(json.dumps(checks,indent=2))
