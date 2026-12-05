"""Replay identical TFROM PPU captures through old and corrected display paths."""
from prepare_cart1131 import *
from test_cart1102 import seed,run
from test_cart1105 import test
from test_cart1115 import display
import loader_cart1102 as spi
import sys

def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state

def replay(key):
    # @CLIP@ must be zero. All mask bits come from the actual game.
    tb=(spi.TESTS/'replay1106.sv').read_text().replace('@PINS@','pins.txt').replace('@CLIP@','0')
    spi.run('old-'+key,BASE/'tf','replay1106',tb,
        'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
        OUT=OUT,pins=OUT/(key+'-pins.txt'))
    display(key,OUT=OUT,GAMES={key:GAMES['avengers']},edition=1131)

def exercise(kind):
    if kind=='intro':
        run('intro',OUT=OUT,CARTS=CARTS,GAMES={'intro':GAMES['avengers']},seed=scene,
            rom=lambda _:rom('avengers'),pins_only=True)
        replay('intro')
    elif kind=='avengers':
        test('avengers',OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
        replay('avengers')
    elif kind=='usa':
        from play_cart1102 import rom as legacy_rom
        copyfile(BASE/'usa.trace',OUT/'usa.trace')
        run('usa',OUT=OUT,CARTS=CARTS,GAMES={'usa':('tf',0x5df3b524)},seed=scene,
            rom=legacy_rom,pins_only=True)
        replay('usa')
    elif kind=='registers':
        tb=(spi.TESTS/'cart1105_tb.sv').read_text().replace('@P@','17').replace('@C@','17')
        tb=tb.replace('a10!==1)$fatal(1,"horizontal reset','a10!==0)$fatal(1,"vertical reset')
        tb=tb.replace("   write_reg('ha000,0);", """   write_reg('ha000,1);#1;if(a10!==1)$fatal(1,"horizontal switch");
   write_reg('ha000,0);""")
        b=OUT/'tf'
        units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-tf',b,'cart1105_tb',units+tb,'',OUT=OUT)
    elif kind=='loader':spi.loader('tf',OUT=OUT,CARTS=CARTS)
    elif kind.startswith('replay-'):replay(kind[7:])
    else:raise ValueError(kind)

if __name__=='__main__':
    for kind in sys.argv[1:] or ['intro','avengers','registers','loader','usa']:exercise(kind)
