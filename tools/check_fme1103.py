"""Check both final links and the actual menu image."""
from prepare_fme1103 import OUT,CARTS
from play_fme1103 import rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify
import sys

ARGS=dict(OUT=OUT,GAMES={'danpei':('fme',0x4f565c1e)},CARTS=CARTS,rom=lambda _:rom())
if __name__=='__main__':
    if 'menu' in sys.argv:menu(OUT,CARTS)
    else:
        d=rom().read_bytes()
        for mode in ('release','debug'):
            menu_ids(mode,OUT,0x94)
            m=Machine(OUT/mode/'link/src',fat16())
            for i,byte in [(6,0x52),(7,0x50),(8,2),(5,16)]:
                h=bytearray(d[:16])
                h[i]=byte
                assert classify(m,bytes(h),len(d))!=0x93
            assert classify(m,d[:16],len(d)-1)==0
        linked(**ARGS)
