"""Compare the released plans to PPU samples and bind the two routes to the ZIPs."""
import json,struct,csv
from play_cart1123 import FRAMES
from prepare_cart1123 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1123 import scene,following
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1123-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1123)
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

def verify():
    data={}
    for key,(board,_) in GAMES.items():
        frame=FRAMES[key]
        for path,n in ((OUT,frame),(OUT/'following',frame+1)):
            assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
        raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
        events=list(struct.iter_unpack('<HHBB',raw))
        d=rom(key).read_bytes()
        assert {v for _,_,v,_ in events}==set(range(7))
        assert all(addr>=0xc000 and cpu==bus==d[16+7*16384+(addr&16383)] for _,addr,cpu,bus in events)
        assert scene(key)[264]==events[-1][2]&7
        initial=dict(conflicts=passed('conflict-'+board,'PASS 131072 UxROM AND writes',OUT),writes=len(events),pages=sorted({v&7 for _,_,v,_ in events}))
        with (OUT/f'final-{board}/sram.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
        corners=sorted({r['corner'] for r in rows})
        assert len(corners)==3
        for corner in corners:
            assert {(r['group'],r['check']) for r in rows if r['corner']==corner}=={
                ('input','setup'),('input','hold'),('output','setup'),('output','hold')}
        initial['sram_corners']=corners
        menu={}
        for kind in ('resume','load','exit','turbo'):
            menu[kind]=next(line for line in (OUT/f'{board}-{kind}.log').read_text(errors='replace').splitlines()
                            if line.startswith('PASS '))
        data[key]=dict(initial=initial,menu=menu,**render(key))
    audit=json.loads((OUT/'audit-nes4.json').read_bytes())
    assert {int(r['crc32'],16) for r in audit if r['header_id']!=r['prior_id']}=={v[1] for v in GAMES.values()}
    for suffix in ('','-nes2','-nes3','-nes4'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(r['crc32'],r['header_id']) for r in before]==[(r['crc32'],r['prior_id']) for r in after]
        assert all(r['result']=='loader_pass' for r in after if r['prior_id'])
    return data

if __name__=='__main__':
    package(edition=1123,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'air':'1943, first flight NMI 1850','contra':'Contra, jungle NMI 1350'},
            collections=('test','nes2','nes3','nes4'),extra=verify(),reference_dir=PRIOR,fit_prefix='final-')
