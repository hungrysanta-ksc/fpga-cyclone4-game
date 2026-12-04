"""Local MMC3 scenes. The release routes by geometry and memory, not CRC."""
import sys,zlib
from functools import partial
from pathlib import Path
from prepare_cart1104 import OUT as PRIOR
from play_cart1102 import capture
from test_cart1102 import seed,run

OUT=PRIOR.with_name('nes-cart1105')
CARTS={'m4sh':(0x96,17,17,0),'m4sc':(0x97,17,18,0),'m4lc':(0x98,18,18,0)}
GAMES={'banana':('m4sc',0xe0dab3b7),'joe':('m4sc',0x394fd25a),'uninvited':('m4sc',0x2515f518),
       'cat':('m4lc',0xc8fd5dbf),'chip2':('m4lc',0x9476e232),'srw2':('m4lc',0x98fc602a),
       'gargoyle':('m4sh',0xda7a9f89)}
FRAMES={'banana':1220,'joe':3100,'uninvited':1900,'cat':8300,'chip2':3000,'srw2':7400,'gargoyle':3900}
def rom(key):
    return next(p for p in (Path.home()/'Downloads/nes2').rglob('*.nes') if zlib.crc32(p.read_bytes())==GAMES[key][1])
ARGS=dict(GAMES=GAMES,OUT=OUT,CARTS=CARTS,rom=rom)
scene=partial(seed,OUT=OUT)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    for key in sys.argv[1:] or GAMES:
        capture(key,FRAMES[key],OUT=OUT,rom=rom)
        print(len(scene(key)),flush=True)
