# SPDX-License-Identifier: MIT
"""Use the same four input routes and add the Dragon Quest II gameplay checkpoint."""
import json
import sys
from unittest.mock import patch
from prepare_boards1328 import OUT
import play_boards1327 as prior
from play_boards1327 import ax,hero,argos,momo
import streams_boards1327 as streams

CAP=OUT/'captures'
GAMES={**prior.GAMES,'dq2':hero.GAMES['dq2']}
CARTS={**prior.CARTS,'ux512':hero.CARTS['ux512']}
SCENES={**prior.SCENES,'dq271':'dq2'}
OLD={**prior.OLD,'dq271':hero.OUT}


def rom(game):
    return hero.rom(game) if game=='dq2' else prior.rom(game)


def direct(game):
    if game!='dq2':return prior.direct(game)
    raw=rom(game).read_bytes()
    assert raw[7]&12==8 and raw[8]>>4==2
    return 0


if __name__=='__main__':
    if 'play' in sys.argv:
        CAP.mkdir(parents=True,exist_ok=True)
        for game,src in zip(GAMES,(ax,hero,momo,argos,hero),strict=True):
            with patch.object(src,'OUT',CAP):
                if src in (ax,hero):src.capture(game)
                else:src.reference(game,src.FRAMES[game])
            print('PASS',game,flush=True)
    if 'streams' in sys.argv:
        result={}
        with patch.object(streams,'OUT',OUT):
            for game in GAMES:
                result[game]=streams.collect(game,get_rom=rom,direct_mode=direct)
                print(game,result[game],flush=True)
        (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
