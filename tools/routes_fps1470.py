# SPDX-License-Identifier: MIT
"""Route the local library samples on the two linked ARM firmwares."""
from play_fps1470 import OUT,CRC,rom
from rtl_fps1470 import REVIEW,KEYS
from targets_cart1457 import route
from unittest.mock import patch
import check_fps1408 as linked
import json,sys


if __name__=='__main__':
    root=OUT/sys.argv[1]
    with patch.multiple(linked,GAMES={'v47':(162,'v47',2658)},rom=lambda _:rom(CRC)):
        linked.check(root,'v47',trace=True)
    result={}
    for i,(k,crc,name) in json.loads((REVIEW/'games.json').read_text()).items():
        if k not in KEYS+['v47']:continue
        game=rom(crc)
        for mode in ['debug','release']:
            assert route(root/mode/'link/src',game.read_bytes())==(int(i),k)
        result[i]=k
        print('PASS',i,k,flush=True)
    assert set(result.values())==set(KEYS)|{'v47'}
    (root/'routes.json').write_text(json.dumps(result,indent=2))
