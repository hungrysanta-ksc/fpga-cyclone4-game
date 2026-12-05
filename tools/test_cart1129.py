"""NMI checkpoint with UNROM bank state and live display pins."""
from prepare_cart1129 import *
from test_cart1102 import seed
from test_cart1105 import test
import test_cart1110 as ux
import sys
from matrix_cart1129 import exercise

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def gameplay(key):
    name=GAMES[key][0]
    test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
    display(key)

def following(key):
    # The game updates CHR RAM during NMI before the displayed scanlines.
    return seed(key,OUT=OUT/'following')

def display(key):
    ux.display(OUT=OUT,board=OUT/GAMES[key][0],scene=following,key=key,edition=1129)

if __name__=='__main__':
    for key in sys.argv[1:] or ['registers','loader',*GAMES]:
        if key in ('registers','loader'):
            exercise(key)
        elif key.startswith('display-'):display(key[8:])
        else:gameplay(key)
