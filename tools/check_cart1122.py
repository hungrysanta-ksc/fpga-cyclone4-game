"""Nes4 board decisions, linked loader, FAT and menu regression."""
from prepare_cart1122 import *
from check_cart1102 import linked, menu, menu_ids
from check_surom1085 import Machine, drive, classify
from audit_cart1104 import audit
import json


def check(mode):
    menu_ids(mode,OUT,0xa4)
    d=rom('genjin').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)==b'\x95'
    assert m.u.mem_read(m.sym['nes_cart_battery'],1)==b'\0'
    for flags in (0,2):
        h=bytearray(d[:16]);h[6]|=flags
        assert classify(m,h,len(d))==0x95
        for delta in (-1,1,512):assert not classify(m,h,len(d)+delta)
        for i,v in [(6,1),(6,8),(7,1),(4,1),(5,1),(8,2)]:
            bad=h.copy();bad[i]^=v
            assert classify(m,bad,len(d))!=0x95
        h[7]=8
        for size in (0,6,7,0x70,0x77):
            h[10]=size
            assert (classify(m,h,len(d))==0x95)==(size in ((0x70,) if flags else (0,7)))
    print('PASS',mode,flush=True)


if __name__=='__main__':
    for mode in ('debug','release'):check(mode)
    linked(**ARGS)
    menu(OUT,CARTS,settle=False)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=40)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
        if folder=='nes4':
            assert all(not r['prior_id'] for r in rows)
            assert [r['crc32'] for r in rows if r['header_id']]==['7a03f696']
