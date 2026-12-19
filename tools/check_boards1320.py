"""Use the same identity, menu and FAT checks on three horizontal profiles."""
import sys
from unittest.mock import patch
import check_boards1319 as old
from check_cart1102 import menu
from play_boards1320 import GAMES,CARTS,rom
from prepare_boards1320 import PROBES,OUT,PRIOR,TREE

IMAGE='/sd2snes/nes-'+TREE+'.bi3'
BASE=PRIOR/'trial01'
RETIRED={'nes-m4sc.bi3','nes-m4t.bi3'}


def routes(arm,mode,installed):
    return old.compare_routes(arm,mode,installed,baseline=BASE,
                              replacements={'/sd2snes/'+k:IMAGE for k in RETIRED})


def suite():
    return patch.multiple(old,GAMES=GAMES,CARTS=CARTS,rom=rom,BASE=BASE,IMAGE=IMAGE)


def saves(arm,key,data):
    with suite():
        old.saves(arm,key,data)


if __name__=='__main__':
    arm,core=[OUT/k for k in sys.argv[1:3]]
    for task in sys.argv[3:]:
        if task=='check':
            with suite():old.check(arm,1320)
        elif task=='menu':menu(core,[TREE],settle=True,client_root=PROBES)
        else:raise ValueError(task)
