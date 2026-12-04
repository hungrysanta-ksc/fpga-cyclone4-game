"""New board selection, save size, battery handling, menu and bad geometry checks."""
from play_cart1104 import ARGS,rom,OUT,CARTS,GAMES
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify
import sys

if __name__=='__main__':
    if 'menu' in sys.argv:
        menu(OUT,CARTS)
    else:
        for mode in ('debug','release'):
            menu_ids(mode,OUT,0x96)
            m=Machine(OUT/mode/'link/src',fat16())
            for key,(name,crc) in GAMES.items():
                d=rom(key).read_bytes()
                b=CARTS[name][0]
                for i,bit in [(6,1),(6,2),(6,4),(6,8),(8,2),(7,1),(5,1)]:
                    h=bytearray(d[:16])
                    h[i]^=bit
                    assert classify(m,bytes(h),len(d))!=b
                assert classify(m,d[:16],len(d)-1)==0
                h=bytearray(d[:16])
                h[7]=8
                h[10]=0x70 if key=='smb3' else 7
                assert classify(m,bytes(h),len(d))==b
                h[8]=16
                assert classify(m,bytes(h),len(d))==0
        linked(**ARGS)
