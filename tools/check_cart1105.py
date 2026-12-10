"""Check the final MMC3 menu selection, battery policy, slot and malformed headers."""
from play_cart1105 import ARGS,rom,OUT,CARTS,GAMES
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify,drive
from audit_cart1104 import audit
from prepare_cart1105 import PRIOR
from pathlib import Path
import sys

def checks(*,OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom):
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0x99)
        for key,(name,crc) in GAMES.items():
            d=rom(key).read_bytes()
            b=CARTS[name][0]
            m=Machine(OUT/mode/'link/src',drive(d))
            m.u.mem_map(0xe000e000,4096)
            m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
            assert m.call('nes_menu_select_rom',0x0807fc00)==1
            assert m.u.mem_read(m.sym['nes_cart_battery'],1)[0]==d[6]&2
            assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==b
            for i,bit in [(6,1),(6,4),(6,8),(8,2),(7,1),(5,1)]:
                h=bytearray(d[:16])
                h[i]^=bit
                assert classify(m,bytes(h),len(d))!=b,(key,i,bit)
            assert classify(m,d[:16],len(d)-1)==0
            h=bytearray(d[:16])
            h[7]=8
            h[8]=0
            h[10]=0x70 if d[6]&2 else 7
            assert classify(m,bytes(h),len(d))==b
            h[8]=16
            assert classify(m,bytes(h),len(d))==0
    linked(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)

if __name__=='__main__':
    if 'menu' in sys.argv:menu(OUT,CARTS)
    elif 'audit' in sys.argv:
        for name in ('nes2','test'):
            audit(Path.home()/'Downloads'/name,OUT=OUT,PRIOR=PRIOR,count=29)
    else:checks()
