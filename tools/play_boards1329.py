# SPDX-License-Identifier: MIT
"""Recreate the seven MMC1 gameplay inputs using their original controller scripts."""
import sys
from unittest.mock import patch
from zlib import crc32
import play_cart1104 as base
import prepare_cart1109 as lion
import play_cart1115 as tsubasa
import play_cart1128 as dream
import play_cart1146 as yoshi
import probe_surom1085 as ref
from prepare_boards1329 import REPO,OUT

CAP=OUT/'captures'
YOSHI=CAP/'nes-cart1146'
PROFILES=dict(dream=dream,yoshi=yoshi,tsubasa=tsubasa,lion=lion,ikari=base,simon=base,chip=base)
CARTS={'s1rom':dream.CARTS['s1rom'],'ser32':yoshi.CARTS['ser32']}
GAMES={k:m.GAMES[k] for k,m in PROFILES.items()}
SCENES={('yoshi35' if k=='yoshi' else k):k for k in GAMES}
OLD={k:PROFILES[g].OUT for k,g in SCENES.items()}


def rom(game):
    f=PROFILES[game].rom(game)
    assert crc32(f.read_bytes())==GAMES[game][1]
    return f


def capture(game):
    CAP.mkdir(parents=True,exist_ok=True)
    with patch.object(ref,'ROOT',REPO):
        if game=='dream':
            with patch.object(dream,'OUT',CAP):
                dream.play(150,'title')
                dream.play(1200)
        elif game=='yoshi':
            with patch.object(yoshi,'OUT',YOSHI):
                yoshi.capture('yoshi')
        elif game=='tsubasa':
            for i,p in enumerate((CAP,CAP/'following')):
                tsubasa.reference(game,3300+i,p)
        else:
            frame={'ikari':1500,'simon':1500,'chip':2100,'lion':3600}[game]
            for i,p in enumerate((CAP,CAP/'following')):
                target=p/'tests/nes-functional/play1102.lua'
                target.parent.mkdir(exist_ok=True,parents=True)
                lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
                if i:
                    lua=lua.replace(' local dq=@SU@',f' if frame>={frame} then emu.setInput({{up=true}},0);return end\n local dq=@SU@')
                target.write_text(lua)
                ref.ROOT=p
                base.capture(game,frame+i,OUT=p,rom=rom)
    print('PASS',game,flush=True)


if __name__=='__main__':
    for game in sys.argv[1:] or GAMES:capture(game)
