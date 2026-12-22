# SPDX-License-Identifier: MIT
"""NTSC Mesen captures, with the same controls and checkpoints as 1148/1149."""
from prepare_boards1325 import OUT
import play_cart1148 as e
import play_cart1149 as b

CAP=OUT/'captures'
CARTS={'v23s':e.CARTS['v23s'],**b.CARTS}
GAMES={k:v for k,v in (e.GAMES|b.GAMES).items() if v[0] in CARTS}
SAVE={'crisis':16,'paro':19,'gradius':17}
SCENES={g+str(s):g for g,s in SAVE.items()}|{'gradius18':'gradius','crisis3':'crisis','paro3':'paro'}

def profile(game):
    return e if GAMES[game][0]=='v23s' else b

def rom(game):
    return profile(game).rom(game)

if __name__=='__main__':
    for game in GAMES:
        src=profile(game)
        e.capture(game,OUT=CAP,controls=src.controls,rom=rom,mirror_mask=1 if src is b else 10)
