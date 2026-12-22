# SPDX-License-Identifier: MIT
"""Keep both original VRC4 input traces and their corresponding NMI samples."""
import play_boards1325 as short
import play_boards1332 as large
from prepare_boards1311 import PROBES,REPO

OUT=PROBES/'nes-window1349'
ORIG={k:x for x in (short,large) for k in x.GAMES}
CARTS=short.CARTS|large.CARTS
GAMES=short.GAMES|large.GAMES
SAVE=short.SAVE|large.SAVE
SCENES=short.SCENES|large.SCENES
SMALL=short.OUT/'trial01/fit/inputs'
LARGE=large.OUT/'trial01/fit/inputs'


def rom(game):
    return ORIG[game].rom(game)


def pad(game,frame):
    return (short.profile(game) if game in short.GAMES else large).pad(game,frame)
