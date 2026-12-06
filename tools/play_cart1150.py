"""VRC7b with CPU A3 register select and direct 8-bit CHR writes."""
from functools import partial
from play_cart1149 import OUT as PRIOR
from play_cart1148 import ROOT,Path,crc32,sys,capture,controls,pad
from screen_cart1148 import record

OUT=PRIOR.with_name('nes-cart1150')
CARTS={'vrc7b':(0xb4,18,18,0)}
GAMES={'tiny2':('vrc7b',0x1f18458f)}

def rom(key):
    return next(f for f in (Path.home()/'Downloads/nes6').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])

def pulses(key):
    return {'start':(8,160,660,135,0,6),'up':(16,600,950,400,0,400),'right':(128,735,7212,255,0,150),
            'b':(2,4500,7212,14,0,6),'a':(1,260,7212,41,0,8)}

pad=partial(pad,pulses=pulses)
controls=partial(controls,pulses=pulses)
if __name__=='__main__':
    for game in GAMES:
        if 'screen' in sys.argv:record(game,OUT=OUT,controls=controls,rom=rom)
        else:capture(game,OUT=OUT,controls=controls,rom=rom,mirror_mask=8,vrc7=True)
