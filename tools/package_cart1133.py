"""Compare the released plans to PPU samples and bind the Taito image to the ZIPs."""
import json,struct
from prepare_cart1133 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1133 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1133-{key}','PASS replay normal=',OUT)
    assert 'valid=1' in replay[-1],replay
    parts=fields(key,OUT=OUT,edition=1133)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    game={'bubble':GAMES['bubble'],'entry':GAMES['bubble']}
    _,p,c,_=CARTS['t48']
    pattern=rom("bubble").read_bytes()[16+2**p:]
    assert len(pattern)==2**c
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=game,inspect_frame=hook)
        assert r['valid'] and r['mask']==0x1e and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))


def verify():
    writes=list(struct.iter_unpack('<HHB',(OUT/'writes.bin').read_bytes()))
    addresses=sorted({a for _,a,_ in writes})
    assert addresses==[0x8000,0x8001,0x8002,0x8003,0xa000,0xa001,0xa002,0xa003,0xc003,0xe000]
    diff=json.loads((OUT/'compare.json').read_bytes())
    assert diff=={'33':[750],'48':[]}
    for suffix in ('','-nes2','-nes3','-nes4'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(r['crc32'],r['header_id']) for r in before]==[(r['crc32'],r['prior_id']) for r in after]
        assert all(r['result']=='loader_pass' for r in after if r['prior_id'])
        assert {r['crc32'] for r in after if r['header_id']!=r['prior_id']}==({'e97c51a4'} if suffix=='-nes4' else set())
    checks=(OUT/'check.log').read_text(errors='replace')
    assert 'PASS Taito 8 clean headers' in checks and 'PASS 4096 files' in checks
    assert len(passed('loader-t48','retained restart, STOP',OUT))==4
    for key,n in [('entry',750),('bubble',1200)]:
        for i,base in enumerate([OUT,OUT/'following']):
            assert (base/(key+'.trace')).read_bytes().startswith(f'{n+i} '.encode())
    prior_image=OUT/'fit-previous/board.rbf'
    same=prior_image.read_bytes()==(OUT/'fit-t48/board.rbf').read_bytes() if prior_image.exists() else None
    return dict(db_off_different_frames=diff,frames_sampled=18,mapper_writes=len(writes),
                explicit_bank_arguments_same_rbf=same,
                controls=[w for w in writes if w[1]>=0xc000],entry=render('entry'),stage=render('bubble'))

if __name__=='__main__':
    package(edition=1133,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'bubble':'Bubble Bobble 2 (J), round 1, NMI 1200'},register_pass='PASS Taito',
            collections=('test','nes2','nes3','nes4'),extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
