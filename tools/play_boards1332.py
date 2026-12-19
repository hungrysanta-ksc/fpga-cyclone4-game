# SPDX-License-Identifier: MIT
"""Capture two 120 s playthroughs with the emulator game database disabled."""
from pathlib import Path
import play_cart1148 as e
import prepare_cart1118 as d
from prepare_boards1311 import PROBES
OUT=PROBES/'nes-window1332'
CAP=OUT/'captures'
CARTS={'v23l':e.CARTS['v23l'],'vrc4d':d.CARTS['vrc4d']}
GAMES={'tiny':e.GAMES['tiny'],'tmnt':d.GAMES['tmnt']}
SAVE={'tiny':17,'tmnt':50}
SCENES={g+str(s):g for g,s in SAVE.items()}|{'tiny3':'tiny','tmnt3':'tmnt'}


def rom(game):
    return (e if game=='tiny' else d).rom(game)


def pulses(game):
    if game=='tiny':return e.pulses(game)
    return {'start':(8,90,740,101,0,6),'right':(128,761,7212,150,0,85),
            'a':(1,126,7212,43,0,6)}


def pad(game,frame):
    return e.pad(game,frame,pulses=pulses)


def controls(lua,key):
    return e.controls(lua,key,pulses=pulses)


if __name__=='__main__':
    for game in GAMES:
        e.capture(game,OUT=CAP,controls=controls,rom=rom,mirror_mask=10 if game=='tiny' else 5)
