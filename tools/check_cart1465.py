# SPDX-License-Identifier: MIT
from prepare_cart1465 import OUT,STRICT
from unittest.mock import patch
from nes_library1458 import rom,save
from targets_cart1457 import route
from check_surom1085 import state
import check_fps1408 as linked
import clock_fps1463 as clock
import re,json
GAMES={'m5u':(0xf0bb7202,132,4),'cool':(0xe0b5fb0c,191,2),
       'm5f':(0xcb387002,193,None),'chrram':(0x4be84aa7,125,109),
       'm5d':(0x203d91ac,182,None),'191':(0xa07c8dab,135,None),
       'n19r':(0xd8e481a4,190,None),'lag':(0xa1e48d00,199,None)}
ARM=OUT/'trial'
def test(name):
    crc,chip,gen=GAMES[name]
    path=rom(crc)
    raw=path.read_bytes()
    b=OUT/name/'board'
    words=int(re.search(r'\bWORDS\s*=\s*(\d+)',(b/'nes_checkpoint_spi.sv').read_text())[1])
    with patch.multiple(linked,GAMES={name:(chip,name,words)},rom=lambda _:path):
        linked.check(ARM,name,trace=True)
    if gen:
        slot=save(crc,1,gen).read_bytes()[36:]
        for mode in ['debug','release']:
            assert route(ARM/mode/'link/src',raw)==(chip,name)
            assert state(chip,crc,len(raw)-16,words*8,root=ARM,mode=mode,has_battery=bool(raw[6]&2),
                         gameplay=slot,header_battery=bool(raw[6]&2),check_lengths=True)==slot
            print('PASS state',mode,name,len(slot),flush=True)
if __name__=='__main__':
    import sys
    for n in sys.argv[1:] or GAMES:test(n)
    clock.OUT=OUT
    rows=[clock.probe('trial',mode,chip,limit) for chip in [132,191] for mode,limit in [('debug',6000),('release',0)]]
    (OUT/'clock.json').write_text(json.dumps(rows))
