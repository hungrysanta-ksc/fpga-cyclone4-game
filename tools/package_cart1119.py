"""Bind a gameplay checkpoint, both linked planners, ROM and physical image."""
import json,struct
from play_cart1119 import FRAMES
from prepare_cart1119 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1119 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

class Pattern:
    def __init__(self,data):
        self.data=data
        self.reads=[0,0]
    def __getitem__(self,address):
        assert 0<=address<len(self.data)
        self.reads[address>>18]+=1
        return self.data[address]

def render(*,OUT=OUT,edition=1119):
    key='deja'
    replay=passed(f'replay-{edition}-deja','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=edition)
    samples=(s.split() for s in (OUT/'deja-pins.txt').read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS['m12']
    data=rom(key).read_bytes()[16+2**p:]
    assert len(data)==2**c
    plans={}
    for mode in ('debug','release'):
        pattern=Pattern(data)
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        r['chr_reads_by_half']=pattern.reads
        assert all(pattern.reads)
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))

def verify():
    frame=FRAMES['deja']
    for path,n in ((OUT,frame),(OUT/'following',frame+1)):
        assert (path/'deja.trace').read_bytes().startswith(f'{n} '.encode())
    raw=(OUT/'deja-raw.trace').read_bytes().rsplit(b'BANKTRACE',1)[1].split(b'IRQSTATE',1)[0]
    writes=[(f,hex(a),v) for f,a,v in struct.iter_unpack('<HHB',raw) if 0x4020<=a<=0x5fff]
    assert writes and writes[-1][2]==16
    audit=json.loads((OUT/'audit-nes3.json').read_bytes())
    assert {r['crc32'] for r in audit if r['header_id']!=r['prior_id']}=={'45bd517b'}
    return dict(extension_writes=writes,**render())

if __name__=='__main__':
    package(edition=1119,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'deja':'First room after Start, NMI 2200'},fit_prefix='fit-b-',
            collections=('test','nes2','nes3'),extra=verify(),reference_dir=PRIOR.with_name("nes-cart1113"))
