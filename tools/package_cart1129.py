"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json,struct,csv
from check_cart1129 import REMAP
from hashlib import sha256
FRAMES=dict(air=1850,contra=1350,duck=2400,momo=4200,argos=1800)
from prepare_cart1129 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1129 import scene,following
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1129-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1129)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=following(key)[784:8976]
    assert pattern==(OUT/(key+'-gameplay.bin')).read_bytes()[784:8976]
    changed=sum(a!=b for a,b in zip(pattern,scene(key)[784:8976]))
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(chr_changed_bytes=changed,planner=plans,replay=replay,reference_pixels=picture(OUT,key))

def validate_scene(key):
    frame=FRAMES[key]
    for path,n in ((OUT,frame),(OUT/'following',frame+1)):
        assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
    trace=OUT/(key+'-raw.trace') if key!='duck' else OUT.with_name('nes-cart1110')/'reference/duck-raw.trace'
    events=list(struct.iter_unpack('<HHBB',trace.read_bytes().rsplit(b'BANKTRACE',1)[1]))
    d=rom(key).read_bytes()
    mask=d[4]-1
    assert all(addr>=0xc000 and bus==d[16+mask*16384+(addr&16383)] for _,addr,cpu,bus in events)
    changed=sum((cpu&mask)!=(cpu&bus&mask) for _,addr,cpu,bus in events)
    assert changed==(141735 if key=='momo' else 0)
    assert scene(key)[264]==events[-1][2]&mask
    display=render(key)
    return dict(writes=len(events),wrong_bank_if_and=changed,**display)

def verify():
    matrix=json.loads((OUT/'matrix.json').read_bytes())
    assert len(matrix['headers'])==32 and matrix['battery_submappers']==[0,1,2]
    migration=json.loads((OUT/'migration.json').read_bytes())
    assert set(migration)==set(GAMES)-{'momo'}
    for key,modes in migration.items():
        current=sha256((OUT/(key+'-gameplay.bin')).read_bytes()).hexdigest()
        assert modes==dict(release=current,debug=current),(key,current,modes)
    data=dict(matrix=matrix,migration=migration)
    for name in CARTS:
        route=OUT/('guard-'+name)
        with (route/'sram.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
        corners=sorted({r['corner'] for r in rows})
        assert len(corners)==3
        for corner in corners:
            assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
        checks=passed('loader-'+name,'retained restart, STOP',OUT)
        assert len(checks)==(16 if name=='unh' else 2)
        data[name]=dict(sram_corners=corners,configurations=len(checks))
    nominal=OUT/'guard-unh/nominal/board.sdc'
    assert nominal.read_text().rstrip()==(OUT/'fit-unh/inputs/board.sdc').read_text().rstrip()
    assert (OUT/'unh/board.sdc').read_text().rstrip().rsplit('\n',1)[0].rstrip()==nominal.read_text().rstrip()
    for suffix in ('','-nes2','-nes3','-nes4'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(r['crc32'],r['header_id']) for r in before]==[(r['crc32'],r['prior_id']) for r in after]
        for r in after:
            ident=0x9d if r['crc32']=='69a50c6b' else REMAP.get(r['prior_id'],r['prior_id'])
            assert r['header_id']==ident and (not ident or r['result']=='loader_pass')
    data['scenes']={key:validate_scene(key) for key in GAMES}
    return data

if __name__=='__main__':
    package(edition=1129,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'air':'1943 first flight','contra':'Contra jungle','duck':'DuckTales Niagara Falls',
                          'argos':'Argos gameplay','momo':'Super Momotarou Dentetsu map, header only'},
            collections=('test','nes2','nes3','nes4'),extra=verify(),reference_dir=OUT.with_name('nes-cart1122'),
            fit_prefix='guard-',register_pass='PASS UxROM',replace_boards=True,remap=REMAP,nominal=('unh',))
