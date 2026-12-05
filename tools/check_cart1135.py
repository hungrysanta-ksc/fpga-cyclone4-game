"""Check EEPROM saves and linked selectors without filename or CRC overrides."""
from play_cart1135 import *
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from audit_cart1104 import audit
from test_nes_compat1125 import check
from nes_compat import Selector,examine
from check_cart1134 import FOLDERS
import struct,json
def check_headers():
    d=rom('knight').read_bytes()
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xaa)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1135').encode() in fw)==(mode=='debug')
        m=Machine(OUT/mode/'link/src',fat16())
        for extended in (True,False):
            h=bytearray(d[:16])
            if not extended:h[7]=0x90;h[10]=h[15]=0
            assert classify(m,h,len(d))==0xa9
            for delta in (-1,1,512):assert not classify(m,h,len(d)+delta)
            for i,bit in ((6,2),(6,8),(6,4),(7,1),(8,16),(10,7),(11,7),(4,4),(5,8)):
                bad=h.copy();bad[i]^=bit
                assert classify(m,bad,len(d))!=0xa9
    assert not examine(rom('knight'),Selector(1134),{})['board']
    assert examine(rom('knight'),Selector(1135),{})['board']=='b159'
    other=bytes(h)+d[16:-1]+bytes([d[-1]^1])
    assert debug_crc(other,OUT,0xa9)==1
    assert run(0xa9,OUT,1,raw=other,image='/sd2snes/nes-b159.bi3')['menu_released']
    print('PASS both Bandai headers, mismatched capacities rejected, no CRC requirement',flush=True)

if __name__=='__main__':
    check_headers()
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=46)
        assert all(r['prior_id']==r['header_id'] or (r['prior_id'],r['header_id'])==(0,0xa9) for r in rows)
    check(1135)
