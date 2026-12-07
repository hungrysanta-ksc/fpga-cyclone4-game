"""Run linked firmware against the two real headers and a synthetic FAT card."""
from prepare_cart1160 import RAM,OUT,PRIOR
from check_cart1102 import menu_ids,Machine,fat16,classify,state
from zlib import crc32
import struct,json,sys

def check(tag,mode):
    s=OUT/mode/'link/src'
    fw=(s/'obj-nes-100/firmware.stm').read_bytes()
    size,crc,inv=struct.unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
    for key in ('progress','game-last','frame','stop'):
        assert (('nes-'+key+'-debug1160').encode() in fw)==(mode=='debug')
    info=json.loads((PRIOR/(tag+'.json')).read_text())
    h=bytes.fromhex(info['header'])
    ident=0xb9 if tag=='z2' else 0xb8
    m=Machine(s,fat16())
    assert classify(m,h,1048592)==ident
    for i,bit in [(4,1),(5,1),(6,2),(7,8),(8,16),(9,1),(11,1)]:
        bad=bytearray(h);bad[i]^=bit
        assert classify(m,bad,1048592) not in (0xb8,0xb9)
    for length in [1048591,1048593]:
        assert not classify(m,h,length)
    menu_ids(mode,OUT,0xba)
    n=state(ident,int(info['crc32'],16),1048576,33505*8+RAM[tag],root=OUT,mode=mode,battery_bytes=RAM[tag],has_battery=True)
    r=dict(profile=ident,flash=len(fw),crc32=f'{crc:08x}',state=n,battery=RAM[tag])
    (OUT/f'{tag}-{mode}.json').write_text(json.dumps(r))
    print(tag,mode,r,flush=True)

if __name__=='__main__':
    for tag in sys.argv[1:] or RAM:
        for mode in ('debug','release'):check(tag,mode)
