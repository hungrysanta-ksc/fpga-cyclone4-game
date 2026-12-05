"""Exercise final ARM builds and L+R menu, and recheck the installed ROM collection."""
from prepare_cart1132 import *
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit

from test_nes_compat1125 import check
from zlib import crc32
import struct
if __name__=='__main__':
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xa8)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1132').encode() in fw)==(mode=='debug')
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
        assert all(r['prior_id']==r['header_id'] for r in rows)
    check(1132)
