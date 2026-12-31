# SPDX-License-Identifier: MIT
from unittest.mock import patch
import json,re
from prepare_cart1464 import OUT,NEW
from nes_library1458 import rom,save
from targets_cart1457 import route
from check_boards1312 import debug_first_data
from check_surom1085 import state
import check_fps1408 as linked
import state_cart1459 as slots
import clock_fps1463 as clock

ARM=OUT/'trial'
LONG=OUT/'long'
GAMES={'mother':(0xa07c8dab,135,'191'),'125':(0xcb387002,193,'m5f'),
       '124':(0x3b0f3aa5,193,'m5f'),'121':(0x4be84aa7,125,'chrram')}

def test(only=None):
    for key,(crc,chip,name) in GAMES.items():
        if only and key not in only:continue
        path=rom(crc)
        raw=path.read_bytes()
        for root,mode in [(ARM,'debug'),(ARM,'release'),(LONG,'debug')]:
            assert route(root/mode/'link/src',raw)==(chip,name)
        b=NEW if chip==135 else OUT/name/'board'
        words=int(re.search(r'\bWORDS\s*=\s*(\d+)',(b/'nes_checkpoint_spi.sv').read_text())[1])
        with patch.multiple(linked,GAMES={key:(chip,name,words)},rom=lambda _:path):
            linked.check(ARM,key,trace=True)
        if chip==135:
            assert debug_first_data(LONG,raw,chip,'/sd2snes/nes-191.bi3')[-1]==0x61
        for root,mode in [(ARM,'debug'),(ARM,'release'),(LONG,'debug')]:
            if chip==135:
                with patch.object(slots,'ARM',root):
                    slots.load_mother(save(crc,0,2),mode)
            battery=bool(raw[6]&2)
            slot=save(crc,1,109).read_bytes()[36:] if key=='121' else None
            assert state(chip,crc,len(raw)-16,words*8,root=root,mode=mode,has_battery=battery,
                         battery_bytes=32768 if chip==193 else 8192,gameplay=slot,
                         header_battery=battery,check_lengths=True)==(slot if slot else words*8)
        print('PASS state',key,words,flush=True)
    clock.OUT=OUT
    rows=[clock.probe(*args) for args in [('trial','debug',135,6000),('trial','release',135,0),
          ('long','debug',135,0),('long','debug',193,6000),('long','debug',125,6000)]]
    (OUT/'clock.json').write_text(json.dumps(rows))
if __name__=='__main__':
    import sys
    test(sys.argv[1:])
