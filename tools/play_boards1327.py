# SPDX-License-Identifier: MIT
"""Replay the existing four gameplay routes with Mesen in a fresh output tree."""
from prepare_boards1327 import OUT
from zlib import crc32
import play_cart1147 as ax
import play_cart1145 as hero
import play_cart1116 as argos
import play_cart1122 as momo
import prepare_cart1129 as ux

CAP=OUT/'captures'
GAMES={'rash':ax.GAMES['rash'],'hera':hero.GAMES['hera'],
       'momo':ux.GAMES['momo'],'argos':ux.GAMES['argos']}
CARTS={'ax256':ax.CARTS['ax256'],'uorb':ux.CARTS['uorb']}
SCENES={'rash46':'rash','hera17':'hera','argos':'argos','momo':'momo'}
OLD={'rash46':ax.OUT,'hera17':hero.OUT,'argos':ux.OUT,'momo':ux.OUT}


def rom(game):
    f=(ax if game=='rash' else hero if game=='hera' else ux).rom(game)
    assert crc32(f.read_bytes())==GAMES[game][1]
    return f


def direct(game):
    raw=rom(game).read_bytes()
    sub=raw[8]>>4 if raw[7]&12==8 else 0
    assert sub in (0,1,2)
    return int(sub!=2)


if __name__=='__main__':
    CAP.mkdir(parents=True,exist_ok=True)
    for game,src in zip(GAMES,(ax,hero,momo,argos),strict=True):
        src.OUT=CAP
        if src in (ax,hero):
            src.capture(game)
        else:
            src.reference(game,src.FRAMES[game])
        print('PASS',game,flush=True)
