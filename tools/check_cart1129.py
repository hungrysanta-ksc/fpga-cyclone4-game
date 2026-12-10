"""Compare both linked UxROM selectors, BEGIN geometry, state and local ROMs."""
from prepare_cart1129 import *
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from check_cart_state1059 import state
from audit_cart1104 import audit
from nes_compat import Selector,examine
import json

REMAP={0xa5:0xa4,0x9a:0xa4}
def synthetic():
    selector=Selector(1129)
    chips=[Machine(OUT/m/'link/src',fat16()) for m in ('debug','release')]
    counts=[]
    for pages in (2,4,8,16):
        for vertical in (0,1):
            for sub in (-1,0,1,2):
                h=bytearray(b'NES\x1a'+bytes((pages,0,32+vertical,0 if sub<0 else 8,max(0,sub)<<4,0,0,7 if sub>=0 else 0))+bytes(4))
                d=bytes(h)+bytes(range(256))*(64*pages)
                for m in chips:
                    assert classify(m,h,len(d))==0xa4
                    for delta in (-1,1,512):assert not classify(m,h,len(d)+delta)
                    for index,bit in [(6,2),(6,4),(6,8),(7,1),(8,0x30),(10,7),(11,8),(12,1)]:
                        bad=h.copy();bad[index]|=bit
                        expected=0x9d if index==6 and bit==2 and pages==16 and vertical and sub<0 else 0
                        assert classify(m,bad,len(d))==expected,(bad.hex(),len(d))
                assert debug_crc(d,OUT,0xa4)==1
                assert run(0xa4,OUT,1,raw=d,image='/sd2snes/nes-unh.bi3')['menu_released']
                f=OUT/'unknown.nes'
                f.write_bytes(d)
                item=examine(f,selector,{})
                assert item['prg_banks']==pages and item['status']=='로더 대상'
                counts.append([pages,vertical,sub,item['bus_conflict']])
                if pages<=4 and not vertical and sub==1:
                    for mode in ('debug','release'):
                        assert state(0xa4,crc32(d),len(d)-16,21264,root=OUT,mode=mode,has_battery=False)==21264
    for sub in (0,1,2):
        h=bytearray(rom('argos').read_bytes()[:16]);h[8]=sub<<4
        d=bytes(h)+bytes(range(256))*1024
        for m in chips:
            assert classify(m,h,len(d))==0x9d
            for i,v in ((6,34),(10,7),(10,0),(11,0),(11,8),(8,48)):
                bad=h.copy();bad[i]=v
                assert classify(m,bad,len(d))==0
        assert debug_crc(d,OUT,0x9d)==1
        assert run(0x9d,OUT,1,raw=d,image='/sd2snes/nes-uorb.bi3')['menu_released']
    base=rom('air').read_bytes()
    for d in (base[:7]+b'DiskDude!'+base[16:],base[:4]+bytes((68,0,32,8,32,15,0,7))+bytes(4)+base[16:]):
        for m in chips:assert classify(m,d[:16],len(d))==0xa4
        assert debug_crc(d,OUT,0xa4)==1
        assert run(0xa4,OUT,1,raw=d,image='/sd2snes/nes-unh.bi3',expected_prg_bytes=131072)['menu_released']
    for m in chips:
        for p,c in [(0,0),(1,0),(3,0),(8,1),(32,0)]:
            assert not classify(m,b'NES\x1a'+bytes((p,c,32))+bytes(9),16+16384*p+8192*c)
    print('PASS synthetic',len(counts),flush=True)
    (OUT/'matrix.json').write_text(json.dumps(dict(headers=counts,battery_submappers=[0,1,2],archaic_and_exponent=True,debug_crc=True,release_begin=True,db=False)))

if __name__=='__main__':
    import sys
    jobs=sys.argv[1:] or ['arm','synthetic','inventory']
    if 'arm' in jobs:
        for mode in ('debug','release'):menu_ids(mode,OUT,0xa8)
        linked(**ARGS)
        menu(OUT,CARTS,settle=False)
    if 'synthetic' in jobs:synthetic()
    if 'inventory' in jobs:
        for folder in ('nes4','test','nes2','nes3'):
            rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
            for r in rows:
                expected=0x9d if r['crc32']=='69a50c6b' else REMAP.get(r['prior_id'],r['prior_id'])
                assert expected==r['header_id'],r
