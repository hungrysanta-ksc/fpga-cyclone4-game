"""Bind both complete SD images to the CNROM wiring and post-start state tests."""
import json
from collections import Counter
from prepare_cart1127 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1127 import scene
from package_cart1104 import package,passed
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1127-{key}','PASS replay normal=',OUT)
    parts=fields(key,OUT=OUT,edition=1127)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=rom(key).read_bytes()[16+32768:]
    assert len(pattern)==32768
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=GAMES,inspect_frame=hook)
        assert r['valid'] and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))

def verify():
    matrix=json.loads((OUT/'matrix.json').read_bytes())
    assert matrix==dict(accepted=48,archaic_and_exponent=True,debug_crc=True,release_begin=True,db=False)
    tests=passed('loader-m3','retained restart, STOP',OUT)
    assert len([s for s in tests if 'retained restart, STOP' in s])==24
    for folder in ('test','nes2','nes3','nes4'):
        f='audit'+('' if folder=='test' else '-'+folder)+'.json'
        before,after=[json.loads((p/f).read_bytes()) for p in (PRIOR,OUT)]
        def signatures(rows):
            return Counter((r['crc32'],r['header_id'],r['result']) for r in rows)
        assert not signatures(before)-signatures(after)
        assert all(r['prior_id']==r['header_id'] for r in after)
    assert 'PASS 4096 files, 4096 mapper numbers' in (OUT/'inventory-test.log').read_text(errors='replace')
    for name in ('sink-program.hex','nes_sink_spi165.sv','nes_sink_bridge165.sv','nes_sink_bus165.sv'):
        assert (OUT/'m3'/name).read_bytes()==(PRIOR/'nr0'/name).read_bytes()
    assert len((OUT/'fit-m3/sram.tsv').read_text().splitlines())==1
    assert "assign RAM_ADDR=0;assign RAM_OE=1;assign RAM_WE=1;assign RAM_DATA=8'hzz;" in (OUT/'m3/fxpak_nes_screen137_top.sv').read_text()
    return dict(matrix=matrix,configurations=24,scenes={key:render(key) for key in GAMES})

if __name__=='__main__':
    package(edition=1127,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'moai':'Moai Kun K, stage 1, NMI 1350','tetris':'Tetris J, falling piece, NMI 1350'},
            replace_boards=True,register_pass='PASS CNROM',collections=('test','nes2','nes3','nes4'),
            extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
