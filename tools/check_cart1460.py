# SPDX-License-Identifier: MIT
from unittest.mock import patch
from prepare_cart1460 import ARM
from nes_library1458 import rom
from check_cart_state1059 import state
import check_fps1408 as linked
import sys

ids={'gun':(0x592d3855,0x9c),'castle':(0x7cc9c669,0x9c),
     'dbz':(0xf6e5c1a7,0xb7),'dan':(0x6b370295,0x90),'gundam':(0xc655f5be,0x90)}

def check():
    games={name:(chip,'x5u',2785) for name,(_,chip) in ids.items()}
    with patch.multiple(linked,GAMES=games,rom=lambda name:rom(ids[name][0])):
        for name in sys.argv[1:] or games:
            linked.check(ARM,name,trace=True)
            if name=='gun':
                for mode in ('debug','release'):
                    assert state(0x9c,ids[name][0],262144,22280,root=ARM,mode=mode,
                                 has_battery=False,header_battery=False,check_lengths=True)==22280
                    print('PASS slot',mode,flush=True)

if __name__=='__main__':
    check()
