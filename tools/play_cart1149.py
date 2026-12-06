"""Mapper 25 VRC4b reference. A0 of the CPU selects odd CHR registers."""
from functools import partial
from play_cart1148 import OUT as PRIOR,ROOT,Path,crc32,sys,capture,controls,pad
from screen_cart1148 import record

OUT=PRIOR.with_name('nes-cart1149')
CARTS={'vrc4b':(0xb3,17,17,0)}
GAMES={'gradius':('vrc4b',0xd213aa0d)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes5').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])

def pulses(key):
    return {'start':(8,300,610,150,0,7),'right':(128,765,7212,190,0,35),
            'left':(64,765,7212,190,90,125),'b':(2,645,7212,9,0,4),
            'a':(1,645,7212,15,0,7)}

pad=partial(pad,pulses=pulses)
controls=partial(controls,pulses=pulses)
if __name__=='__main__':
    for game in GAMES:
        if 'screen' in sys.argv:record(game,OUT=OUT,controls=controls,rom=rom)
        else:capture(game,OUT=OUT,controls=controls,rom=rom,mirror_mask=1)
