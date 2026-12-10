"""Validate both link products, including non-battery and existing battery paths."""
from pathlib import Path
from prepare_cart1112 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from audit_cart1104 import audit
from check_cart_state1059 import state

def check(mode):
    menu_ids(mode,OUT,0x9c)
    d=rom('dream').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x90
    assert not m.u.mem_read(m.sym['nes_cart_battery'],1)[0]
    assert classify(m,d[:16],len(d))==0x90
    for index,value in [(6,0x51),(6,0x52),(6,0x54),(6,0x58),(7,8),(7,1),
                        (4,16),(5,64),(8,0),(8,2),(9,1),(10,7)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x90,(index,value)
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    assert state(0x90,0x12345678,0x180000,22280,root=OUT,mode=mode,has_battery=True)==22280
    print('PASS battery and legacy header',mode,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS,state_size=22280)
    menu(OUT,CARTS)
    for folder in ('nes2','test'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=32)
