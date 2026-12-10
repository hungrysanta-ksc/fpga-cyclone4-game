"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from play_cart1151 import *
from prepare_cart1152 import OUT,PRIOR
ARGS=dict(OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom)
from check_cart1102 import linked,menu,menu_ids
from audit_cart1104 import audit
from test_nes_compat1125 import check
import struct,subprocess,sys
from shutil import copyfile
FOLDERS=('test','nes2','nes3','nes4','nes5','nes6','fixed1')
def headers(mode):
    from check_surom1085 import Machine,fat16,classify
    m=Machine(OUT/mode/'link/src',fat16())
    for key in GAMES:
        raw=rom(key).read_bytes()
        ident=CARTS[GAMES[key][0]][0]
        assert classify(m,raw[:16],len(raw))==ident
        h=bytearray(raw[:16])
        h[4]=64
        assert classify(m,h,1048592)==0x84
        h[4]=32
        for ix,x in [(6,1),(6,2),(6,4),(7,8),(8,16),(9,1),(10,16),(11,1),(4,8),(5,1)]:
            bad=h.copy();bad[ix]^=x
            assert not classify(m,bad,len(raw)),(key,ix)
        for n in (-1,1,512):assert not classify(m,raw[:16],len(raw)+n)
def variants():
    from check_surom1085 import run,debug_crc
    for key,(name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        ident=CARTS[name][0]
        other=raw[:-1]+bytes([raw[-1]^1])
        assert debug_crc(other,OUT,ident)==1
        assert run(ident,OUT,1,raw=other,image='/sd2snes/nes-'+name+'.bi3')['menu_released']
    (OUT/'variants.log').write_text('PASS MMC5-512 variants')
def inventory():
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1152'],check=True)

def verify():
    inventory()
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xb6)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1152').encode() in fw)==(mode=='debug')
    variants()
    linked(**ARGS,state_size=22280)
    for name in CARTS:
        menu(OUT,[name],settle=False)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=58)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and (r.get('board') in CARTS)) for r in rows)
    check(1152)
if __name__=='__main__':verify()
