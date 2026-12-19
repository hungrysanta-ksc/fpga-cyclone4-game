# SPDX-License-Identifier: MIT
"""Record gameplay and the prior Don Doko Don display regressions."""
from pathlib import Path
import play_cart1133 as small
import play_cart1140 as large
import play_cart1141 as split
from play_cart1140 import GAMES,CARTS,rom

CAP=Path(__file__).resolve().parents[2]/'probes/nes-window1324/captures'
FRAMES={'bubble':1200,'don':935,'don2':1050,'entry':630,'over':3330,'endgame':7110}

if __name__=='__main__':
    CAP.mkdir(parents=True,exist_ok=True)
    small.OUT=large.OUT=split.OUT=CAP
    for key,n in FRAMES.items():
        if key=='bubble':small.play(n)
        elif key in GAMES:large.play(key,n)
        else:split.play(key,n)
