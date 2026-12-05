"""Exercise final ARM builds and L+R menu, and recheck the installed ROM collection."""
from prepare_cart1133 import *
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit

from test_nes_compat1125 import check
from zlib import crc32
import struct
if __name__=='__main__':
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xa9)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1133').encode() in fw)==(mode=='debug')
    linked(**ARGS)
    from check_surom1085 import Machine,fat16,classify,debug_crc,run
    from nes_compat import Selector,examine
    devices=[Machine(OUT/m/'link/src',fat16()) for m in ('debug','release')]
    sel=Selector(1133)
    info=examine(rom('bubble'),sel,{})
    assert info['effective_mapper']==48 and info['effective_mirroring']=='H'
    for mapper in (33,48):
        for vertical in (0,1):
            for ext in (0,8):
                h=bytearray(b'NES\x1a')+bytearray((8,16,((mapper&15)<<4)|vertical,(mapper&240)|ext))+bytearray(8)
                d=bytes(h)+bytes(range(256))*1024
                for m in devices:
                    assert classify(m,h,len(d))==0xa8
                    for delta in (-1,1,512):assert not classify(m,h,len(d)+delta)
                    for i,bit in ((6,2),(6,8),(6,4),(7,1),(8,16),(10,7),(11,7),(4,4),(5,8)):
                        bad=h.copy();bad[i]^=bit
                        assert classify(m,bad,len(d))!=0xa8
                assert debug_crc(d,OUT,0xa8)==1
                assert run(0xa8,OUT,1,raw=d,image='/sd2snes/nes-t48.bi3')['menu_released']
    print('PASS Taito 8 clean headers, both loaders and invalid variants',flush=True)
    menu(OUT,CARTS,settle=True)
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=45)
        assert all(not r['prior_id'] or r['prior_id']==r['header_id'] for r in rows)
    check(1133)
