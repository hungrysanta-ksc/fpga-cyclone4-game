"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json,struct
from play_cart1117 import FRAMES
from prepare_cart1117 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1117 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1117-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1117)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    pattern=bytearray(pattern*(2 if c==17 else 1))
    pattern[:4096]=scene(key)[784:4880]
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))

def verify():
    data={}
    for key,(board,_) in GAMES.items():
        frame=FRAMES[key]
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
        raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
        events=list(struct.iter_unpack('<HHB',raw))
        assert not any(a<0x6000 for _,a,_ in events)
        sel=0
        writes=[]
        for _,a,v in events:
            if a&0xe001==0x8000:sel=v
            if a&0xe001==0x8001 and sel&7<6:writes.append(v)
        assert min(writes)<4 and max(writes)>=4
        initial=dict(ram_writes=sum(v<4 for v in writes),rom_writes=sum(v>=4 for v in writes),
                     upper_selects=sum(v>=128 for v in writes),access_5000_5fff=0)
        menu={}
        for kind in ('resume','load','exit','turbo'):
            menu[kind]=next(line for line in (OUT/f'{board}-{kind}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS '))
        data[key]=dict(initial=initial,menu=menu,**render(key))
    audit=json.loads((OUT/'audit-nes3.json').read_bytes())
    assert {int(r['crc32'],16) for r in audit if r['header_id']!=r['prior_id']}=={v[1] for v in GAMES.values()}
    data['shared']={name:passed(name,signal,OUT) for name,signal in (
        ('tile','PASS mixed tile'),('snapshot','PASS M9K snapshot'),('irq','PASS mixed MMC3 A12'))}
    return data

if __name__=='__main__':
    package(edition=1117,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={k:f'Playing after Start at NMI {n}' for k,n in FRAMES.items()},
            words=2146,fit_prefix='fit-e-',
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
