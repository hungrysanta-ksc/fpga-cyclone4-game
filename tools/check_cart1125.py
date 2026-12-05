"""Nes4 board decisions, linked loader, FAT and menu regression."""
from prepare_cart1125 import *
from check_cart1102 import linked, menu, menu_ids
from check_surom1085 import Machine, drive, classify
from audit_cart1104 import audit


def check(mode,*,OUT=OUT):
    menu_ids(mode,OUT,0xa8)
    d=rom('boko').read_bytes()
    m=Machine(OUT/mode/'link/src',drive(d))
    m.u.mem_map(0xe000e000,4096)
    m.u.mem_write(0x0807fc00,b'0:/test.nes\0')
    assert m.call('nes_menu_select_rom',0x0807fc00)==1
    assert m.u.mem_read(m.sym['nes_board_id'],1)==b'\xa7'
    assert m.u.mem_read(m.sym['nes_cart_battery'],1)==b'\0'
    for delta in (-1,1,512):assert not classify(m,d[:16],len(d)+delta)
    for pages in (1,2):
        length=16+pages*16384+8192
        for vertical in (0,1):
            for fmt in (0,8):
                h=bytearray(b'NES\x1a'+bytes((pages,1,vertical,fmt))+bytes(8))
                assert classify(m,h,length)==0xa7
                for idx,v in ((6,2),(6,4),(6,8),(7,1),(8,16),(10,7),(11,7),(12,1)):
                    bad=h.copy();bad[idx]|=v
                    assert not classify(m,bad,length)
                if mode=='release':
                    from check_surom1085 import run
                    raw=bytes(h)+bytes(range(256))*((length-16)//256)
                    assert run(0xa7,OUT,1,raw=raw,image='/sd2snes/nes-nr0.bi3')['menu_released']
    for pages,pattern in ((1,0),(2,2),(3,1),(4,1)):
        h=bytearray(b'NES\x1a'+bytes((pages,pattern))+bytes(10))
        assert not classify(m,h,16+pages*16384+pattern*8192)
    print('PASS',mode,flush=True)


def regression(*,OUT=OUT,PRIOR=PRIOR,ARGS=ARGS):
    for mode in ('debug','release'):check(mode,OUT=OUT)
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)

if __name__=='__main__':regression()
