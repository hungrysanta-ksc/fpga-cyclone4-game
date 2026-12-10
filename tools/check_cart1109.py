"""Check both firmware builds against real headers and a battery/no-battery pair."""
from pathlib import Path
from prepare_cart1109 import OUT,PRIOR,CARTS,ARGS,rom
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,drive,classify
from check_cart_state1059 import state
from play_cart1104 import rom as old_rom
from audit_cart1104 import audit

def selection(mode,data):
    m=Machine(OUT/mode/'link/src',drive(data))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)[0]==0x94
    assert m.u.mem_read(m.sym['nes_cart_battery'],1)[0]==data[6]&2
    return m

def check(mode):
    menu_ids(mode,OUT,0x9a)
    d=rom('lion').read_bytes()
    m=selection(mode,d)
    for flag in (0,2):
        for extended in (False,True):
            for size in (0,1,2,7,0x60,0x70,0x77,0x80):
                h=bytearray(d[:16])
                h[6]=16|flag
                h[7]=8 if extended else 0
                h[10 if extended else 8]=size
                expected=(size==0x70 if flag else size in (0,7)) if extended else size<=1
                assert (classify(m,bytes(h),len(d))==0x94)==expected,(flag,extended,size)
    for index,value in [(6,0x13),(6,0x16),(6,0x1a),(7,1),(4,16),(5,8)]:
        h=bytearray(d[:16])
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x94
    for index,value in [(8,16),(11,7),(12,1)]:
        h=bytearray(d[:16])
        h[7]=8
        h[10]=0x70
        h[index]=value
        assert classify(m,bytes(h),len(d))!=0x94
    for delta in (-1,1):
        assert not classify(m,d[:16],len(d)+delta)
    chip=old_rom('chip').read_bytes()
    selection(mode,chip)
    assert state(0x94,0xf1844688,len(chip)-16,21264,root=OUT,mode=mode,has_battery=False)==21264
    print('PASS battery selection, headers and volatile game',mode,flush=True)

if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    menu(OUT,CARTS)
    for folder in ('nes2','test'):
        audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=30)
