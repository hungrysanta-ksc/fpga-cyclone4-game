"""Run the same post-start gates for the two replaced boards."""
import sys
from prepare_cart1106 import OUT,CARTS,GAMES,scene,ARGS
from test_cart1105 import batch

if __name__=='__main__':
    batch(sys.argv[1:],OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
