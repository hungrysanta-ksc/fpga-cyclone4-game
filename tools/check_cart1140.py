"""Verify both live ARM routes, quick saves, L+R and the seven collections."""
from play_cart1140 import *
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
    from nes_compat import Selector,examine
    sel=Selector(1140)
    for k in GAMES:
        raw=rom(k).read_bytes()
        assert bool(classify(old,raw[:16],len(raw)))==(k=='bubble')
        assert classify(cpu,raw[:16],len(raw))==0xa8
        info=examine(rom(k),sel,{})
        assert info['board']==GAMES[k][0] and info['effective_mapper']==(33 if k=='don' else 48)
        for delta in (-1,1):assert not classify(cpu,raw[:16],len(raw)+delta)
    for mapper in (33,48):
        for vertical in (0,1):
            for ext in (0,8):
                h=bytearray(b'NES\x1a')+bytearray((8,32,((mapper&15)<<4)|vertical,(mapper&240)|ext))+bytearray(8)
                n=0x60010
                assert classify(cpu,h,n)==0xa8
                for delta in (-1,1,512):assert not classify(cpu,h,n+delta)
                for i,bit in ((6,2),(6,8),(6,4),(7,1),(8,16),(10,7),(11,7),(4,4),(5,8)):
                    bad=h.copy();bad[i]^=bit
                    assert classify(cpu,bad,n)!=0xa8
                if ext:
                    h[4],h[5],h[9]=17<<2,18<<2,255
                    assert classify(cpu,h,n)==0xa8

def variants():
    from check_surom1085 import debug_crc,run
    for mapper in (33,48):
        for vertical in (0,1):
            for ext in (0,8):
                h=b'NES\x1a'+bytes((8,32,((mapper&15)<<4)|vertical,(mapper&240)|ext))+bytes(8)
                data=h+bytes(range(256))*1536
                assert crc32(data) not in [crc for name,crc in GAMES.values()]
                assert debug_crc(data,OUT,0xa8)==1
                assert run(0xa8,OUT,1,raw=data,image='/sd2snes/nes-t48x.bi3')['menu_released']
    (OUT/'variants.log').write_text('PASS 8 Taito 128/256 header variants on both links')

def inventory():
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/nes_compat.py'),'--edition','1140'],check=True)

def verify():
    inventory()
    for mode in ('debug','release'):
        headers(mode)
        menu_ids(mode,OUT,0xaa)
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1140').encode() in fw)==(mode=='debug')
    variants()
    linked(**ARGS)
    for name in CARTS:
        menu(OUT,[name],settle=True)
        for kind in ('resume','load','exit','turbo'):
            copyfile(OUT/f'menu-{kind}.log',OUT/f'{name}-menu-{kind}.log')
    for folder in FOLDERS:
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=46)
        assert all(r['prior_id']==r['header_id'] or (not r['prior_id'] and r.get('board') in CARTS) for r in rows)
    check(1140)
if __name__=='__main__':verify()
