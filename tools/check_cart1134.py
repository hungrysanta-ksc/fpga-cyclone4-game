"""Verify both live ARM routes, legacy rejection, L+R, saves and the five collections."""
from play_cart1134 import *
from check_cart1102 import linked,menu,menu_ids,debug_crc
from audit_cart1104 import audit
from test_nes_compat1125 import check
from nes_compat import Selector,examine
import struct,json
from shutil import copyfile
FOLDERS=('test','nes2','nes3','nes4','nes5')
def windows():
    from test_clip1070 import run
    client=OUT/'client'
    client.mkdir(exist_ok=True)
    base=OUT.parent/'nes-compat1070/client'
    game=bytearray((base/'sink165.sfc').read_bytes())
    program=bytes.fromhex((OUT/'unh/sink-program.hex').read_text())
    assert game[:0x13c0]==program[:0x13c0] and game[0x1a40:0x1c00]==program[0x1a40:]
    assert program[0x13c0:0x1400]==game[0x7fc0:0x8000]
    game[:len(program)]=program
    (client/'sink165.sfc').write_bytes(game)
    (client/'body.bin').write_bytes((base/'body.bin').read_bytes())
    rows=run(OUT)
    (OUT/'clip.json').write_text(json.dumps(rows))

def check_launch():
    raw=rom('cocoron').read_bytes()
    assert debug_crc(raw,PRIOR,0x86,reentry=False)==0
    assert debug_crc(raw,OUT,0x86,reentry=False,resolved=0x8f,image=b"/sd2snes/nes-su.bi3")==b"/sd2snes/nes-su.bi3"
    assert debug_crc(raw,OUT,0x8f,resolved=0x8f)==1

def verify():
    windows()
    for mode in ('debug','release'):
        menu_ids(mode,OUT,0xa9)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1134').encode() in fw)==(mode=='debug')
    assert not examine(rom('cocoron'),Selector(1133),{})['board']
    assert examine(rom('cocoron'),Selector(1134),{})['board']=='su'
    check_launch()
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=name=='unh')
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=45)
        assert all(r['prior_id']==r['header_id'] for r in rows)
    check(1134)
if __name__=='__main__':verify()
