# SPDX-License-Identifier: MIT
"""Re-use 1349 VRC4 references and regenerate Tiny Toon 2 at the original NMI."""
from prepare_boards1362 import *
import play_boards1349 as four
import play_cart1150 as seven
CARTS=four.CARTS|seven.CARTS
GAMES=four.GAMES|seven.GAMES
SAVE=four.SAVE|{'tiny2':21}
SAMPLES={g:g+str(n) for g,n in SAVE.items()}
SCENES=four.SCENES|{'tiny2'+str(n):'tiny2' for n in (7,11,38,21)}
CAP=OUT/'capture'
def rom(game):
    return (seven if game=='tiny2' else four).rom(game)
if __name__=='__main__':
    seven.capture('tiny2',OUT=CAP,controls=seven.controls,rom=seven.rom,mirror_mask=8,vrc7=True)
