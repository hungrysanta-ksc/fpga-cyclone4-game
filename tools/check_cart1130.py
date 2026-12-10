"""Verify content-gated legacy correction and standard CNROM admission independently."""
import json,sys,struct
from play_cart1130 import OUT,PRIOR,ARGS,CARTS,rom,Path,crc32
from check_cart1102 import linked,menu,menu_ids
from check_surom1085 import Machine,fat16,classify,debug_crc,run
from audit_cart1104 import audit
from nes_compat import Selector,examine
from test_nes_compat1125 import check

def guards():
    data=rom('city').read_bytes()
    sel=Selector(1130)
    assert not Selector(1129)(data[:16],len(data))
    probe=OUT/'renamed.bin'
    probe.write_bytes(data)
    row=examine(probe,sel,{})
    assert row['board']=='m3' and row['effective_mapper']==3 and row['effective_mirroring']=='V'
    for mode in ('debug','release'):
        m=Machine(OUT/mode/'link/src',fat16())
        fw=(OUT/mode/'link/src/obj-nes-100/firmware.stm').read_bytes()
        size,crc,inv=struct.unpack_from('<III',fw,8)
        assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
        for tag in ('progress','game-last','frame','stop'):
            assert (('nes-'+tag+'-debug1130').encode() in fw)==(mode=='debug')
        for pos,val in ((6,1),(6,2),(6,4),(6,8),(7,8),(7,1),(8,1),(9,1)):
            h=bytearray(data[:16]);h[pos]=val
            assert not classify(m,h,len(data))
        for delta in (-1,1,512):assert not classify(m,data[:16],len(data)+delta)
    for pos in (16,32784,len(data)-1):
        bad=data[:pos]+bytes((data[pos]^1,))+data[pos+1:]
        probe.write_bytes(bad)
        assert not examine(probe,sel,{})['board']
        assert not debug_crc(bad,OUT,0x81)
        assert run(0x81,OUT,1,raw=bad,image='/sd2snes/nes-m3.bi3',reject_crc=True)['rejected_before_start']
    for flags in (48,49):
        normal=data[:6]+bytes((flags,))+bad[7:]
        probe.write_bytes(normal)
        assert examine(probe,sel,{})['board']=='m3'
        assert debug_crc(normal,OUT,0x81)
        assert run(0x81,OUT,1,raw=normal,image='/sd2snes/nes-m3.bi3')['menu_released']
    (OUT/'guards.json').write_text(json.dumps(dict(denied_changes=[16,32784,len(data)-1],
        ordinary_cnrom=[48,49],db_required=False,header_guards_per_link=11)))
    print('PASS legacy guards, independent ordinary CNROM',flush=True)

if __name__=='__main__':
    jobs=sys.argv[1:] or ['arm','guards','audit','inventory']
    if 'arm' in jobs:
        for mode in ('debug','release'):menu_ids(mode,OUT,0xa8)
        linked(**ARGS)
        menu(OUT,CARTS,settle=True)
    if 'guards' in jobs:guards()
    if 'audit' in jobs:
        for folder in ('nes4','test','nes2','nes3'):
            rows=audit(Path.home()/'Downloads'/folder,OUT=OUT,PRIOR=PRIOR,count=44)
            for r in rows:assert r['header_id']==(0x81 if r['crc32']=='d6aa21b6' else r['prior_id'])
    if 'inventory' in jobs:check(1130)
