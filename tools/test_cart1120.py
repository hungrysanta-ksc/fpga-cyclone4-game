"""Check MMC3 A12, page extension, saved scene and high tile capture."""
from prepare_cart1120 import *
from test_cart1119 import scene as original_scene, tile_and_registers
from test_cart1105 import test
from test_cart1112 import display
import loader_cart1102 as spi
from edge_cart1120 import edge
import sys

def scene(key):
    return original_scene(key,OUT=OUT)

def gameplay():
    test('deja',scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES)
    display('deja',OUT=OUT,name='m12',edition=1120)

def extras():
    spi.loader('m12',OUT=OUT,CARTS=CARTS)
    tile_and_registers(OUT=OUT)

if __name__=='__main__':
    for job in sys.argv[1:] or ['edge','gameplay','extras']:
        {'edge':edge,'extras':extras,'gameplay':gameplay}[job]()
