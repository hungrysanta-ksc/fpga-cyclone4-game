# SPDX-License-Identifier: MIT
from review_cart1468 import OUT,BASE
from unittest.mock import patch
from nes_library1458 import rom,save
from targets_cart1457 import route
from check_surom1085 import state
import check_fps1408 as linked
import json,sys

def run(i):
    root=OUT/'trial'
    k,crc,name=json.loads((OUT/'games.json').read_text())[str(i)]
    game=rom(crc)
    raw=game.read_bytes()
    words={'m5u':2785,'sxu':6754,'mxr':2146,'v47':2658,'v26':2658}[k]
    for mode in ('debug','release'):
        assert route(root/mode/'link/src',raw)==(i,k)==route(BASE/'trial'/mode/'link/src',raw)
    print('PASS selector',i,k,flush=True)
    if i not in (128,181,160,162,192):return
    with patch.multiple(linked,GAMES={k:(i,k,words)},rom=lambda _:game):
        linked.check(root,k,trace=True)
    if i==162:
        slot=save(crc,1,4).read_bytes()[36:]
        for mode in ['debug','release']:
            assert state(i,crc,len(raw)-16,words*8,root=root,mode=mode,has_battery=bool(raw[6]&2),
                        gameplay=slot,header_battery=bool(raw[6]&2),check_lengths=True)==slot
            print('PASS state',mode,k,len(slot),flush=True)

if __name__=='__main__':
    for i in (map(int,sys.argv[1:]) if sys.argv[1:] else [128,181,136,159,160,177,178,179,180,192,162]):run(i)
