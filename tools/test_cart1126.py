"""Reproduce the two NROM reads and repeat the 1125 tests on the corrected board."""
from functools import partial
import sys
from prepare_cart1126 import OUT, ARGS
from test_cart1125 import exercise, scene as seed
from edge_cart1126 import edge

scene=partial(seed,OUT=OUT)

if __name__=='__main__':
    for part in sys.argv[1:] or ['edge','registers','loader','game','display']:
        if part=='edge':
            edge()
        else:
            exercise(part,OUT=OUT,ARGS=ARGS,scene=scene,edition=1126)
