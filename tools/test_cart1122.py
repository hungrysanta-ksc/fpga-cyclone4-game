"""Post-start cartridge save and cold load under the Starter wrapper."""
from prepare_cart1122 import *
from test_cart1102 import seed
from test_cart1105 import test
import test_cart1115 as mm
import loader_cart1102 as spi
import sys


def scene(key):
    state=seed(key,OUT=OUT)
    assert state[5*8+1]&0x20 and state[5*8]&16
    state[2*8+4]&=~8
    return state


def exercise(key):
    name=GAMES[key][0]
    b=OUT/name
    test(key,scene=scene,OUT=OUT,CARTS={name:CARTS[name]},GAMES=GAMES,ARGS=ARGS)
    if key=='genjin':
        mm.display(key,OUT=OUT,GAMES=GAMES,edition=1122)
        spi.loader(name,OUT=OUT,CARTS=CARTS)
        tb=(spi.TESTS/'cart1104_tb.sv').read_text().replace('@MMC1@','0')
        units=(b/'rtl/regs_savestates.sv').read_text()+'\nimport regs_savestates::*;\n'
        spi.run('registers-'+name,b,'cart1104_tb',units+(b/'cart_nrom.sv').read_text()+'\n'+tb,'',OUT=OUT)


if __name__=='__main__':
    for key in sys.argv[1:] or ['genjin']:exercise(key)
