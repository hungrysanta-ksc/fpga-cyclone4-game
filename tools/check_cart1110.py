"""Exercise the linked UxROM header selector and both actual SD paths."""
from pathlib import Path
from prepare_cart1110 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from audit_cart1104 import audit

def check(mode):
    menu_ids(mode,OUT,0x9b)
    d=rom('duck').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x9a
    assert not m.u.mem_read(m.sym['nes_cart_battery'],1)[0]
    assert classify(m,d[:16],len(d))==0x9a
    for index,value in [(6,0x20),(6,0x23),(6,0x25),(6,0x29),(7,1),(4,8),(5,1),(8,2)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x9a,(index,value)
    for sub in range(3):
        for work in (0,7):
            for pattern in (0,6,7,8,0x70):
                h=bytearray(d[:16])
                h[7:12]=bytes([8,sub<<4,0,work,pattern])
                assert (classify(m,bytes(h),len(d))==0x9a)==(sub<=1 and not work and pattern==7),(sub,work,pattern)
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    print('PASS UxROM selection and negative headers',mode,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    menu(OUT,CARTS)
    for folder in ('nes2','test'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=31)
