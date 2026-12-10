"""Bind both complete SD images to the CNROM wiring and post-start state tests."""
import json
import struct
from PIL import Image
from play_cart1130 import OUT,PRIOR,CARTS,ARGS,GAMES,rom,BOARD
from test_cart1130 import scene
from package_cart1104 import package,passed
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1130-{key}','PASS replay normal=',OUT)
    parts=fields(key,OUT=OUT,edition=1130)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=rom(key).read_bytes()[16+32768:]
    assert len(pattern)==16384
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))

def compare():
    diff={}
    for kind in ('vertical','horizontal','original'):
        series={}
        for frame in range(150,1351,150):
            f=f'city-shot{frame}.png'
            a,b=[Image.open(d/f).convert('RGB') for d in (OUT,OUT/kind)]
            assert a.size==b.size==(256,240)
            series[frame]=sum(a.getpixel((x,y))!=b.getpixel((x,y)) for x in range(256) for y in range(240))
        diff[kind]=series
    assert not any(diff['vertical'].values())
    assert diff['original']==diff['horizontal'] and diff['horizontal'][1350]==9872
    raw=rom('city').read_bytes()
    prg=raw[16:32784]
    writes=list(struct.iter_unpack('<HHBB',(OUT/'city-raw.trace').read_bytes().rsplit(b'BANKTRACE',1)[1]))
    assert all(a>=0x8000 and b==prg[a-0x8000] and (v&b&1)==0 for _,a,v,b in writes)
    assert len(writes)==1163
    changed=sum(a!=b for a,b in zip(raw[32784:40976],raw[40976:]))
    assert changed==4682
    return dict(full_frame_pixel_differences=diff,chr_bank_differences=changed,
                writes=len(writes),selected_banks=[0],header=raw[:16].hex())

def verify():
    guards=json.loads((OUT/'guards.json').read_bytes())
    assert guards['denied_changes']==[16,32784,49167]
    for d,n in ((OUT,1350),(OUT/'following',1351)):
        assert (d/'city.trace').read_bytes().startswith(f'{n} '.encode())
    for name in ('loader','registers'):
        f=name+'-m3-vsim.log'
        assert (OUT/f).read_bytes()==(BOARD/f).read_bytes()
    assert len(passed('loader-m3','retained restart, STOP',OUT))==24
    for folder in ('test','nes2','nes3','nes4'):
        name='audit'+('' if folder=='test' else '-'+folder)+'.json'
        a,b=[json.loads((d/name).read_bytes()) for d in (PRIOR,OUT)]
        assert [(x['crc32'],x['header_id']) for x in a]==[(x['crc32'],x['prior_id']) for x in b]
        assert all(x['header_id']==(129 if x['crc32']=='d6aa21b6' else x['prior_id']) for x in b)
    assert 'PASS 4096 files, 4096 mapper numbers' in (OUT/'check.log').read_text(errors='replace')
    return dict(guards=guards,reference=compare(),scenes={'city':render('city')})

if __name__=='__main__':
    package(edition=1130,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'city':'City Connection J, first stage driving, NMI 1350'},
            reuse_fit=BOARD,register_pass='PASS CNROM',collections=('test','nes2','nes3','nes4'),
            extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
