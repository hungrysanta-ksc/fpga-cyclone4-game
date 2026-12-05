"""Require the staircase failure on 1113 and pixel-accurate recovery on both 1114 links."""
import json,zlib
from prepare_cart1114 import OUT,PRIOR,ARGS,CARTS,GAMES,rom
from test_cart1114 import scene,slot
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(tag,pins):
    key='castle'
    log=passed(f'replay-{tag}-castle','PASS replay normal=',OUT)
    assert log[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=tag)
    samples=(p.split() for p in (pins/'castle-pins.txt').read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=rom(key).read_bytes()[16+262144:]
    assert len(pattern)==131072
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=log,groups=len(parts[0])//33,patches=len(parts[7])//256,
                prior_arm_on_new_capture=execute(PRIOR,'debug',key,parts,CARTS=CARTS,GAMES=GAMES))

def verify():
    assert (OUT/'castle.trace').read_bytes().startswith(b'80 57427 ')
    slots={}
    for bank in 'ab':
        slots[bank]=f'{zlib.crc32(slot(bank)):08x}'
        for action in ('up','still'):
            data=json.loads((OUT/f'{bank}-{action}.json').read_bytes())
            assert len(data)==160
            assert [i for i,(n,_,_) in enumerate(data) if n==1]==(list(range(53,72)) if (bank,action)==('b','up') else [])
    old=passed('replay-1113-castle','PASS replay normal=',OUT)
    assert old[-1].endswith('valid=0')
    captures={}
    for tag in ('1113','1114','opening'):
        lines=(OUT/f'replay-{tag}-castle-vsim.log').read_text(errors='replace').splitlines()
        captures[tag]=[s[2:] for s in lines if s.startswith(('# DETAIL ','# CAPTURE '))]
        assert len(captures[tag])==2 and 'pins=77151' in captures[tag][1]
    assert 'compact=08 raster=00' in captures['1113'][0] and 'errors=0000800' in captures['1113'][1]
    assert all('valid=1 errors=0000000 patcherr=00 rows=224' in captures[tag][1] for tag in ('1114','opening'))
    assert 'groups=32 objects=16 palettes=1 raw=2' in captures['1114'][1]
    return dict(captures=captures,slot_crc=slots,reference_single_color_inclusive=[53,71],old=old,
                stairs=render('1114',OUT),stage=render('opening',PRIOR),reference_pixels=picture(OUT))

if __name__=='__main__':
    package(edition=1114,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'castle':'Slot 1b with Up, room after stairs at reference field 80'},words=2785,
            collections=('test','nes2','nes3'),extra=verify(),replace_boards=True,reference_dir=PRIOR)
