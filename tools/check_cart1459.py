# SPDX-License-Identifier: MIT
from unittest.mock import patch
from prepare_cart1459 import ARM
from nes_library1458 import rom
import check_fps1408 as linked
import sys

games={'mother':(0x87,'191',1890),'goemon':(0xc9,'v4c',2785)}
crcs={'mother':0xa07c8dab,'goemon':0x0fa9d87c}

if __name__=='__main__':
    with patch.multiple(linked,GAMES=games,rom=lambda game:rom(crcs[game])):
        for game in sys.argv[1:] or games:
            linked.check(ARM,game,trace=True)
