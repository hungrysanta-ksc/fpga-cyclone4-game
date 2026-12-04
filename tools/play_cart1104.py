"""Play from power-on for reference and initialize both RTL replays."""
from prepare_cart1104 import OUT,CARTS
from pathlib import Path
from zlib import crc32
from functools import partial
from play_cart1102 import capture
from test_cart1102 import seed,run
import sys

GAMES={'ikari':('s1rom',0x9a6120af),'smb3':('m4b',0x5a04eed7),
       'simon':('s1rom',0xa9c2c503),'chip':('s1rom',0xf1844688)}
def rom(key):
    folder='nes2' if key in ('simon','chip') else 'test'
    return next(p for p in (Path.home()/'Downloads'/folder).rglob('*.nes') if crc32(p.read_bytes())==GAMES[key][1])
ARGS=dict(GAMES=GAMES,OUT=OUT,CARTS=CARTS,rom=rom)
scene=partial(seed,OUT=OUT)
if __name__=='__main__':
    for key in sys.argv[1:] or GAMES:
        capture(key,{'ikari':1500,'smb3':1440,'simon':1500,'chip':2100}[key],OUT=OUT,rom=rom)
        print(len(scene(key)))
