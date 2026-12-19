"""Capture post-start NMIs for both page-select modes, using local ROMs."""
import sys
from prepare_boards1319 import OUT
import play_cart1105 as mm
import play_cart1116 as tx

GAMES={k:g for k,g in (mm.GAMES|tx.GAMES).items() if g[0] in ('m4lc','txs')}
CARTS={'m4lc':mm.CARTS['m4lc'],'txs':tx.CARTS['txs']}
FRAMES={k:(mm.FRAMES|tx.FRAMES)[k] for k in GAMES}
CAP=OUT/'captures'


def rom(key):
    return (tx if key=='arma' else mm).rom(key)


if __name__=='__main__':
    (CAP/'following').mkdir(parents=True,exist_ok=True)
    tx.OUT=CAP
    for key in sys.argv[1:] or ('arma','chip2','cat','srw2'):
        if key=='arma':
            tx.reference(key,FRAMES[key])
        else:
            for i,path in enumerate((CAP,CAP/'following')):
                mm.capture(key,FRAMES[key]+i,OUT=path,rom=rom)
