"""Exercise the final 1107 links including the HKROM selector and the L+R overlay."""
from prepare_cart1107 import ARGS,OUT,CARTS,PRIOR,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,classify,drive
from audit_cart1104 import audit
from pathlib import Path

def checks():
    d=rom('star').read_bytes()
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0x9a)
        m=Machine(OUT/mode/'link/src',drive(d))
        m.u.mem_map(0xe000e000,4096)
        m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
        assert m.call('nes_menu_select_rom',0x0807fc00)==1
        assert m.u.mem_read(m.sym['nes_cart_battery'],1)[0]==2
        assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x99
        for i,value in [(6,0x40),(6,0x43),(6,0x46),(7,9),(8,0),(8,32),(10,0x70),(11,7),(4,8),(5,16)]:
            h=bytearray(d[:16])
            h[i]=value
            assert classify(m,bytes(h),len(d))!=0x99,(mode,i,value)
        assert classify(m,d[:16],len(d)-1)==0
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)

if __name__=='__main__':
    checks()
    for folder in ('nes2','test'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=30)
