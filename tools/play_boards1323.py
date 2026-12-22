# SPDX-License-Identifier: MIT
"""Capture both Bandai families at gameplay NMI, with serial boot traffic."""
from prepare_boards1323 import OUT
import play_cart1135 as narrow
import play_cart1142 as wide

GAMES={**narrow.GAMES,'z1':wide.GAMES['z1']}
CARTS={**narrow.CARTS,'b159x':wide.CARTS['b159x']}
CAP=OUT/'captures'


def rom(key):
    return (narrow if key=='knight' else wide).rom(key)


if __name__=='__main__':
    CAP.mkdir(parents=True,exist_ok=True)
    narrow.OUT=wide.OUT=CAP
    narrow.play(0)
    narrow.play(3900)
    wide.play('z1',3150)
