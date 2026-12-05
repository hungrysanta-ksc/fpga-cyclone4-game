"""Use both final ARM links and independent full-file SPI BEGIN assertions."""
from prepare_cart1127 import *
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from audit_cart1104 import audit
from nes_compat import Selector, examine
import json

def synthetic():
    selector=Selector(1127)
    chips=[Machine(OUT/m/'link/src',fat16()) for m in ('debug','release')]
    count=0
    base=rom('moai').read_bytes()
    archaic=base[:7]+b'DiskDude!'+base[16:]
    exponent=base[:4]+bytes((60,60,49,8,16,255))+bytes(6)+base[16:]
    for d in (archaic,exponent):
        for m in chips:assert classify(m,d[:16],len(d))==0x81
        assert debug_crc(d,OUT,0x81)==1
        assert run(0x81,OUT,1,raw=d,expected_prg_bytes=32768,image='/sd2snes/nes-m3.bi3')['menu_released']
    for m in chips:assert not classify(m,archaic[:15]+b'?',len(archaic))
    for pages in (1,2):
        for banks in (1,2,4):
            for vertical in (0,1):
                for sub in (-1,0,1,2):
                    header=bytearray(b'NES\x1a'+bytes((pages,banks,48+vertical,0 if sub<0 else 8,max(0,sub)<<4))+bytes(7))
                    d=bytes(header)+bytes(range(256))*(64*pages+32*banks)
                    for m in chips:
                        assert classify(m,header,len(d))==0x81
                        for delta in (-1,1,512):assert not classify(m,header,len(d)+delta)
                        for index,bit in [(6,2),(6,4),(6,8),(7,1),(8,0x30),(10,7),(11,7),(12,1)]:
                            h=header.copy();h[index]|=bit
                            assert not classify(m,h,len(d))
                    assert debug_crc(d,OUT,0x81)==1
                    assert run(0x81,OUT,1,raw=d,image='/sd2snes/nes-m3.bi3')['menu_released']
                    f=OUT/'unknown.nes'
                    f.write_bytes(d)
                    assert examine(f,selector,{})['status']=='로더 대상'
                    count+=1
    for m in chips:
        for p,c in [(0,1),(1,0),(1,3),(2,8),(4,4)]:
            assert not classify(m,b'NES\x1a'+bytes((p,c,48))+bytes(9),16+16384*p+8192*c)
    print('PASS synthetic',count,flush=True)
    (OUT/'matrix.json').write_text(json.dumps(dict(accepted=count,archaic_and_exponent=True,debug_crc=True,release_begin=True,db=False)))

if __name__=='__main__':
    for mode in ('debug','release'):menu_ids(mode,OUT,0xa8)
    linked(**ARGS)
    menu(OUT,CARTS,settle=True)
    synthetic()
    for folder in ('nes4','test','nes2','nes3'):
        rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
        assert all(r['prior_id']==r['header_id'] for r in rows)
