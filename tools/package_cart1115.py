"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json
from prepare_cart1115 import OUT,PRIOR,MMC1,CARTS,ARGS,GAMES,rom
from test_cart1115 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1115-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1115)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=rom(key).read_bytes()[16+2**p:]
    assert len(pattern)==2**c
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
        frame=3300 if key=='tsubasa' else 3600
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
        initial=(OUT/(key+'-init.trace')).read_text().splitlines()
        assert [line.split()[0] for line in initial]==['control','data','render']
        assert initial[0].endswith('8000 1a' if key=='tsubasa' else 'a000 00')
        menu={}
        for kind in ('resume','load','exit','turbo'):
            menu[kind]=next(line for line in (OUT/f'{board}-{kind}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS '))
        data[key]=dict(initial=initial,menu=menu,**render(key))
    audit=json.loads((OUT/'audit-nes3.json').read_bytes())
    assert {int(r['crc32'],16) for r in audit if r['header_id']!=r['prior_id']}=={v[1] for v in GAMES.values()}
    return data

if __name__=='__main__':
    package(edition=1115,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'tsubasa':'First match, command selection at 3300','ultra':'Action stage at 3600'},
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"),fit_prefix="fit-b-",
            reuse_fit={'s1rom':MMC1})
