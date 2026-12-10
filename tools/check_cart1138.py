"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from play_cart1138 import *
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit
from test_nes_compat1125 import check
import struct,json
from shutil import copyfile
FOLDERS=('test','nes2','nes3','nes4','nes5','nes6','fixed1')
def headers(mode):
    from check_surom1085 import Machine,fat16,classify,run
    cpu=Machine(OUT/mode/'link/src',fat16())
    old=Machine(PRIOR/mode/'link/src',fat16())
    for k in GAMES:
        raw=rom(k).read_bytes()
        assert not classify(old,raw[:16],len(raw))
        assert classify(cpu,raw[:16],len(raw))==0x98
        for delta in (-1,1):assert not classify(cpu,raw[:16],len(raw)+delta)
    w=rom('wood').read_bytes()
    for i in range(10,16):
        bad=bytearray(w[:16])
        bad[i]^=1
        assert not classify(cpu,bad,len(w))
    for fmt in (0,8):
        for flags in range(16):
            h=bytearray(w[:6]+bytes([64+flags,fmt])+bytes(8))
            if fmt:h[10]=0x70 if flags&2 else 7
            n=len(w)+512*bool(flags&4)
            assert (classify(cpu,h,n)==0x98)==(flags<8)
            if fmt:
                h[10]=7 if flags&2 else 0x70
                assert not classify(cpu,h,n)
    if mode=='release':
        horizontal=w[:6]+bytes([66])+bytes(9)+w[16:]
        assert run(0x98,OUT,1,raw=horizontal,image='/sd2snes/nes-m4lc.bi3')['menu_released']

def verify():
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xaa)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1138').encode() in fw)==(mode=='debug')
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=True)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=46)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and r.get('board')=='m4lv') for r in rows)
    check(1138)
if __name__=='__main__':verify()
