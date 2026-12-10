"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from play_cart1139 import *
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit
from test_nes_compat1125 import check
import struct,subprocess
from shutil import copyfile
FOLDERS=('test','nes2','nes3','nes4','nes5','nes6','fixed1')
def headers(mode):
    from check_surom1085 import Machine,fat16,classify,run
    cpu=Machine(OUT/mode/'link/src',fat16())
    old=Machine(PRIOR/mode/'link/src',fat16())
    for k in GAMES:
        raw=rom(k).read_bytes()
        assert not classify(old,raw[:16],len(raw))
        assert classify(cpu,raw[:16],len(raw))==0x89
        for delta in (-1,1):assert not classify(cpu,raw[:16],len(raw)+delta)
    for k in GAMES:
        raw=rom(k).read_bytes()
        for fmt in (0,8):
            for flags in range(16):
                h=bytearray(raw[:6]+bytes([64+flags,fmt])+bytes(8))
                if fmt:h[10]=0x70 if flags&2 else 7
                n=len(raw)+512*bool(flags&4)
                assert (classify(cpu,h,n)==0x89)==(flags in (1,3)),(k,fmt,flags)
                if fmt:
                    h[10]=7 if flags&2 else 0x70
                    assert not classify(cpu,h,n)
        # NES 2.0 exponent encoding must follow the decoded byte count.
        bits=CARTS[GAMES[k][0]][1]
        ext=bytearray(raw[:16])
        ext[4]=ext[5]=bits<<2
        ext[7]=8
        ext[9]=255
        ext[10]=0x70 if raw[6]&2 else 7
        assert classify(cpu,ext,len(raw))==0x89
        h=bytearray(raw[:16])
        h[5]=8 if k=='sol' else 16
        assert classify(cpu,h,16+h[4]*16384+h[5]*8192)!=0x89
    if mode=='release':
        horizontal=raw[:6]+bytes([64])+bytes(9)
        assert not classify(cpu,horizontal,len(raw))

def inventory():
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1139'],check=True)

def verify():
    inventory()
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xaa)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1139').encode() in fw)==(mode=='debug')
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=True)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=46)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and r.get('board') in CARTS) for r in rows)
    check(1139)
if __name__=='__main__':verify()
