"""Replay identical S1ROM PPU captures through old and corrected display paths."""
from prepare_cart1128 import *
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
    spi.run('old-'+key,MMC1/'s1rom','replay1106',tb,
        'nes_native_planes165 nes_native_compact181 nes_native_raster181 nes_patch_rows181 nes_patch_capture181 nes_native_frame201',
        OUT=OUT,pins=OUT/(key+'-pins.txt'))
    display(key,OUT=OUT,GAMES={key:GAMES['dream']},edition=1128)

def exercise(kind):
    if kind=='title':
        run('title',OUT=OUT,CARTS=CARTS,GAMES={'title':GAMES['dream']},seed=scene,
            rom=lambda _:rom('dream'),pins_only=True)
        replay('title')
    elif kind=='dream':
        test('dream',OUT=OUT,CARTS=CARTS,GAMES=GAMES,scene=scene,ARGS=ARGS)
        replay('dream')
    elif kind=='regression':
        previous=OUT.with_name('nes-cart1115')
        copyfile(previous/'tsubasa-pins.txt',OUT/'tsubasa-pins.txt')
        display('tsubasa',OUT=OUT,GAMES={'tsubasa':GAMES['dream']},edition=1128)
    elif kind=='registers':
        tb=(spi.TESTS/'cart1104_tb.sv').read_text().replace('@MMC1@','1').replace('@P@','17').replace('@C@','17')
        b=OUT/'s1rom'
        units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'+(b/'cart_nrom.sv').read_text()+'\n'
        spi.run('registers-s1rom',b,'cart1104_tb',units+tb,'',OUT=OUT)
    elif kind=='loader':spi.loader('s1rom',OUT=OUT,CARTS=CARTS)
    elif kind.startswith('replay-'):replay(kind[7:])
    else:raise ValueError(kind)

if __name__=='__main__':
    for kind in sys.argv[1:] or ['title','dream','registers','loader','regression']:exercise(kind)
