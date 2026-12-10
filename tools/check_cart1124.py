"""Nes4 board decisions, linked loader, FAT and menu regression."""
from prepare_cart1124 import *
from check_cart1102 import linked, menu, menu_ids
from check_surom1085 import Machine, drive, classify
from audit_cart1104 import audit
import json


def check(mode):
    menu_ids(mode,OUT,0xa7)
    d=rom('bat').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)==b'\xa6'
    assert m.u.mem_read(m.sym['nes_cart_battery'],1)==b'\0'
    for delta in (-1,1,512):assert not classify(m,d[:16],len(d)+delta)
    for i,v in [(6,1),(6,2),(6,8),(7,1),(4,1),(5,1),(8,2)]:
        bad=bytearray(d[:16]);bad[i]^=v
        assert classify(m,bad,len(d))!=0xa6
    for size,ident in ((16,0xa6),(32,0x93)):
        h=bytearray(d[:16]);h[5]=size
        length=16+131072+8192*size
        for units in (0,1,2):
            h[8]=units
            assert classify(m,h,length)==(ident if units<2 else 0)
        h[7]|=8;h[8]=0;h[10]=7
        assert classify(m,h,length)==ident
        for idx,v in ((8,16),(10,6),(10,0x70),(11,7)):
            bad=h.copy();bad[idx]=v
            assert not classify(m,bad,length)
    print('PASS',mode,flush=True)


if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=43)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
