# SPDX-License-Identifier: MIT
"""Run the NROM core from the same gameplay NMI used for 1302."""
from stage_nes_slots1303 import ROOT as OUT
from test_galaga1302 import GAMES,CARTS,rom,scene,run,checkpoint
from test_cart1137 import display
from shutil import copyfile
import sys

def exercise():
    def configure(tb):
        k='nes_probe core('
        assert tb.count(k)==1 and '.nr_config(' not in tb and '%d %h %h %h %h' in tb
        return tb.replace(k,k+".nr_config(2'b00),").replace('%d %h %h %h %h','%d %b %h %h %h')
    run('galaga',OUT=OUT,GAMES=GAMES,CARTS=CARTS,seed=scene,rom=rom,record_trace=True,adapt=configure,buttons=0)
    display('galaga',OUT=OUT,GAMES=GAMES,edition=1303)
    checkpoint(OUT=OUT,CARTS=CARTS,cart_name='nr0',scene='galaga')

if __name__=='__main__':
    if sys.argv[1]=='exercise': exercise()
    else:
        from compare_galaga1303 import simulate
        simulate()
