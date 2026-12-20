# SPDX-License-Identifier: MIT
"""Reuse both families' Mesen captures and per-write mapper traces."""
import play_boards1328 as au
import play_boards1340 as axu
GAMES={**au.GAMES,**axu.GAMES}
CARTS={**au.CARTS,**axu.CARTS}
SCENES={**au.SCENES,**axu.SCENES}
CONFIG={**axu.CONFIG,**{k:4 if k=='dq2' else int(k=='rash')+2*au.direct(k) for k in au.GAMES}}


def family(game):
    return au if game in au.GAMES else axu


def rom(game):
    return family(game).rom(game)


def chip(game):
    return au.CARTS[GAMES[game][0]] if game in au.GAMES else axu.chip(game)
