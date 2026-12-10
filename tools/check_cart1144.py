"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from play_cart1144 import *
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
        ident=0xab if key=='dai' else 0xac
        assert classify(m,raw[:16],len(raw))==(0xaa if key=='dai' else ident)
        h=bytearray(raw[:16]);h[6:11]=bytes.fromhex('0018400000')
        assert classify(m,h,len(raw))==ident
        for ix,x in [(6,2),(6,4),(8,16),(10,48),(11,7),(4,8)]:
            bad=h.copy();bad[ix]^=x
            assert not classify(m,bad,len(raw))
        for n in (-1,1,512):assert not classify(m,raw[:16],len(raw)+n)
def variants():
    from check_surom1085 import run,debug_crc
    for key,(name,_) in GAMES.items():
        raw=rom(key).read_bytes()
        ident=CARTS[name][0]
        provisional=0xaa if key=='dai' else ident
        im=('/sd2snes/nes-'+name+'.bi3').encode()
        assert debug_crc(raw,OUT,provisional,reentry=False,resolved=ident,
                         initial_image=b'/sd2snes/nes-b16e.bi3' if key=='dai' else im,image=im)==im
        bad=raw[:-1]+bytes([raw[-1]^1])
        assert not debug_crc(bad,OUT,provisional)
        assert run(provisional,OUT,1,raw=bad,reject_crc=True)['rejected_before_start']
        explicit=raw[:6]+bytes.fromhex('0018400000')+raw[11:]
        assert debug_crc(explicit,OUT,ident)==1
        assert run(ident,OUT,1,raw=explicit,image=im.decode())['menu_released']
    (OUT/'variants.log').write_text('PASS explicit FCG and legacy selection')
def inventory():
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1144'],check=True)

def verify():
    inventory()
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xad)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1144').encode() in fw)==(mode=='debug')
    variants()
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=True)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=49)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and (r.get('board') in CARTS or r['result']=='ambiguous_fcg')) for r in rows)
    check(1144)
if __name__=='__main__':verify()
