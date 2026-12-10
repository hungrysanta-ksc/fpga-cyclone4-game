"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from prepare_cart1142 import *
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
        assert classify(m,raw[:16],len(raw))==0xaa
        for n in (-1,1,512):assert not classify(m,raw[:16],len(raw)+n)
    for mapper,sub,work in [(159,0,16),(16,5,32)]:
        h=bytearray(b'NES'+bytes((26,16,32,(mapper%16)*16+2,(mapper&240)+8,sub*16,0,work))+bytes(5))
        assert classify(m,h,0x80010)==(0xaa if mapper==16 else 0xa9)
        for ix,x in [(6,2),(6,4),(8,16),(10,48),(11,7),(4,8)]:
            bad=h.copy();bad[ix]^=x
            assert not classify(m,bad,0x80010)
def variants():
    from check_surom1085 import run,debug_crc
    for ident,name,header in [(0xa9,'b159x','f298000010'),(0xaa,'b16e','0218500020')]:
        raw=bytearray(rom('z1').read_bytes())
        raw[6:11]=bytes.fromhex(header)
        raw=bytes(raw)
        assert debug_crc(raw,OUT,ident)==1
        assert run(ident,OUT,1,raw=raw,image='/sd2snes/nes-'+name+'.bi3')['menu_released']
    for key,(name,_) in GAMES.items():
        im=('/sd2snes/nes-'+name+'.bi3').encode()
        assert debug_crc(rom(key).read_bytes(),OUT,0xaa,reentry=False,resolved=CARTS[name][0],
                         initial_image=b'/sd2snes/nes-b16e.bi3',image=im)==im
    (OUT/'variants.log').write_text('PASS explicit Bandai and legacy selection')
def inventory():
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1142'],check=True)

def verify():
    inventory()
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xab)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1142').encode() in fw)==(mode=='debug')
    variants()
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=True)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=47)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and (r.get('board') in CARTS or r['result']=='ambiguous_fcg')) for r in rows)
    check(1142)
if __name__=='__main__':verify()
