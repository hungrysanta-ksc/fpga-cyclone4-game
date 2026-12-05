"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json,struct,csv
from play_cart1116 import FRAMES
from prepare_cart1116 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1116 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1116-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1116)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=rom(key).read_bytes()[16+2**p:]
    if key=='argos':pattern=scene(key)[784:8976]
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
        frame=FRAMES[key]
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
        raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
        events=list(struct.iter_unpack('<HHBB',raw))
        if key=='argos':
            d=rom(key).read_bytes()
            assert all(addr>=0xc000 and cpu==bus==d[16+15*16384+(addr&16383)] for _,addr,cpu,bus in events)
            assert scene(key)[264]==events[-1][2]&15
            initial=dict(conflicts=passed('conflict-uorb','PASS 131072 UxROM AND writes',OUT),writes=len(events),pages=sorted({v&15 for _,_,v,_ in events}))
            with (OUT/'fit-uorb/sram.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
            corners=sorted({r['corner'] for r in rows})
            assert len(corners)==3
            for corner in corners:
                assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                    ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
            initial['sram_corners']=corners
        else:
            sel=0
            pages=set()
            for _,addr,cpu,_ in events:
                if addr&0xe001==0x8000:sel=cpu
                if addr&0xe001==0x8001 and sel&7<6:pages.add((sel>>7,sel&7,cpu>>7))
            assert {p[2] for p in pages}=={0,1}
            initial=dict(writes=len(events),ciram=sorted(pages))
        menu={}
        for kind in ('resume','load','exit','turbo'):
            menu[kind]=next(line for line in (OUT/f'{board}-{kind}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS '))
        data[key]=dict(initial=initial,menu=menu,**render(key))
    audit=json.loads((OUT/'audit-nes3.json').read_bytes())
    assert {int(r['crc32'],16) for r in audit if r['header_id']!=r['prior_id']}=={v[1] for v in GAMES.values()}
    return data

if __name__=='__main__':
    package(edition=1116,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'argos':'Stage 1 at NMI 1800','arma':'First city action stage at NMI 1950'},
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
