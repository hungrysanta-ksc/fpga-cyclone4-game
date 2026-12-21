# SPDX-License-Identifier: MIT
"""Retained 2785-word captures from the stairs and the automatic battle."""
from prepare_boards1345 import OUT,PROBES,SMALL,LARGE
import prepare_cart1113 as stairs
import play_cart1154 as battle
from hashlib import sha256

CARTS={**stairs.CARTS,**battle.CARTS}
GAMES={**stairs.GAMES,**battle.GAMES}
ORIGINAL={'castle':SMALL,'zrev':LARGE}
SCENES={'castle':'castle','slot':'zrev'}
INPUT={'castle':PROBES/'nes-cart1114/castle-gameplay.bin',
       'slot':PROBES/'nes-cart1158/slot-gameplay.bin'}


HASH={'castle': 'b21e4c59c8fbd3e79467a365e858063304c0ef6c4d0d6311ea6c4410ba3abc5f', 'slot': '5ce592a2816e4c18969359ef9943cfd611986f93c2d545405e75bc535998729e'}

def rom(game):
    return (stairs if game=='castle' else battle).rom(game)


def payload(key):
    data=INPUT[key].read_bytes()
    assert len(data)==22280 and sha256(data).hexdigest()==HASH[key]
    return data

if __name__=='__main__':
    import test_cart1114 as stairs_replay
    stairs_replay.OUT=OUT/'stairs'
    stairs_replay.OUT.mkdir(exist_ok=True)
    stairs_replay.slot=lambda _:payload('castle')
    stairs_replay.reference('b',True)
    stairs_replay.bind(80)
    print('PASS stairs replay',flush=True)
    import replay_cart1158 as replay
    replay.OUT=OUT/'capture'
    replay.payload=lambda:payload('slot')
    replay.replay(8100,'right=f>=5580 and f<5590,a=(f<5150 or f>=5616) and f%24<5')
    for f in (5940,5941,7200,7201):
        assert (replay.OUT/f'n{f}.trace').is_file()
    print('PASS battle replay')
