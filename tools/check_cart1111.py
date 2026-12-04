"""Exercise both linked selectors, menu entry, save and reload."""
from pathlib import Path
from prepare_cart1111 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0x9c)
    d=rom('friday').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x9b
    assert not m.u.mem_read(m.sym['nes_cart_battery'],1)[0]
    assert classify(m,d[:16],len(d))==0x9b
    for index,value in [(6,0x30),(6,0x33),(6,0x35),(6,0x39),(7,0),(7,9),
                        (4,1),(5,8),(8,0),(8,16),(8,48),(10,7),(11,7),(12,1)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x9b,(index,value)
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    print('PASS CNROM selection and negative headers',mode,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    menu(OUT,CARTS)
    for folder in ('nes2','test'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=32)
