"""Bind the verified Bandai map compactor, both links and a battle checkpoint."""
from play_cart1143 import *
from test_cart1143 import scene
from package_cart1104 import passed,archives,programmer,timing,digest,decode
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans
from check_cart1102 import reload
from count_cart1143 import count
import json,sys

def detail(key):
    before=passed('replay-1143-'+key,'PASS replay',OUT)[-1]
    after=passed('replay-fixed-'+key,'PASS replay',OUT)[-1]
    assert after.endswith('valid=1')
    tally=None
    if key in ('f1800','f2100'):
        tally=count(key)
        assert tally==dict(original=33,exact=32,shared_lines=[230])
        assert before.endswith('valid=0') and 'valid=0 errors=0000800' in (OUT/f'replay-1143-{key}-vsim.log').read_text(errors='replace')
    parts=fields(key,OUT=OUT,edition='fixed')
    pins=(OUT/(key+'-pins.txt')).read_bytes()
    pixels=bytes(int(c,16) for _,_,y,x,c in map(bytes.split,pins.splitlines()) if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=rom('z3').read_bytes()[16+262144:]
    games={key:GAMES['z3']}
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        result=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=games,inspect_frame=hook)
        assert result['valid'] and result['plans'] and result['reconstructed_mismatches']==0,(key,result)
        plans[mode]=result
    assert plans['debug']==plans['release']
    old=execute(PRIOR,'debug',key,parts,CARTS=CARTS,GAMES=games)
    if tally:
        assert len(parts[0])==32*33 and old['valid']==0 and old['error']==5
    if key=='f1800':
        # Simulate a late alternate low plane on the last line of the
        # repeated group: it must also block the preceding fold.
        y=223
        tag=parts[0][(parts[1][y]>>3)*33]&16383
        fine=parts[1][y]&7
        parts[3].append((tag<<19)|((y*33)<<6)|(fine<<3)|(fine^1))
        for mode in plans:
            bad=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES=games)
            assert not bad['valid'] and bad['error']==5
        parts[3].pop()
    n,d=compare_picture(OUT,key)
    assert n==57344
    print(key,before,after,len(parts[0])//33,plans['debug'],len(d),old,flush=True)
    return dict(row_tally=tally,before=before,after=after,groups=len(parts[0])//33,final_arm=plans,
                prior_arm_with_new_groups=old,reference_pixels=n,reference_diff=len(d),
                differing_lines=sorted(set(y for x,y,c,rgb in d)),pin_sha256=digest(pins))

def package():
    route=OUT/'fit-b16e'
    for f in (OUT/'fixed/b16e').rglob('*'):
        if f.is_file():
            rel=f.relative_to(OUT/'fixed/b16e')
            assert f.read_bytes()==(route/'inputs'/rel).read_bytes()
            if rel.name!='nes_native_compact181.sv':assert f.read_bytes()==(PRIOR/'b16e'/rel).read_bytes()
    board=timing(route)
    image,_=programmer(route,route,1143)
    assert decode(image)==(route/'board.rbf').read_bytes()
    board.update(board_sha256=digest(image),rbf_sha256=digest(decode(image)))
    assert 'PASS 4096 files' in (OUT/'check.log').read_text(errors='replace')
    arm=json.loads((OUT/'arm.json').read_bytes())
    assert arm['z3']['menu']['menu_released'] and arm['z3']['debug']==arm['z3']['release']==21264
    prior=json.loads((ROOT/'analysis/nes-cart1142.json').read_bytes())
    fw={m:digest((OUT/m/'link/src/obj-nes-100/firmware.stm').read_bytes()) for m in prior['archives']}
    spi=passed('slot-checkpoint','PASS cart SPI 2658 words each way',OUT)
    data=(OUT/'slot-gameplay.bin').read_bytes()
    assert len(data)==21264 and data!=scene('slot')
    trace=passed('slot','PASS SAVE STOP cold LOAD 64 fetches 61440 pixels',OUT)
    assert (OUT/'slot-pins.txt').read_bytes()==(OUT/'f1800-pins.txt').read_bytes()
    assert sum('visible pixels=61440' in l for l in trace)==3 and 'SAVE gameplay words=2658' in trace
    trial=dict(game='z3',rom_crc32='ae9a9c3d',scene='Opening event battle, NMI 1800',spi=spi,
            continued=True,cold_load=True,saved_bytes=len(data),saved_sha256=digest(data),
            compared_pixels=61440,cpu_fetches=64,trace=trace,firmware=fw,board_sha256=digest(image),
            reloaded={m:reload('z3',m,data,OUT=OUT,CARTS=CARTS,GAMES=GAMES,rom=rom) for m in fw})
    guard=passed('replay-negative-f1800','valid=0 errors=0000800',OUT)
    menu={k:next(l for l in (OUT/f'menu-{k}.log').read_text(errors='replace').splitlines()
              if l.startswith('PASS ')) for k in ('resume','load','exit','turbo')}
    display={f'f{n}':detail(f'f{n}') for n in frames if n!=2700}
    # This transition deliberately switches rendering off. The next NMI was
    # blank, so do not claim a reference picture or a successful replay here.
    blank=passed('replay-1143-f2700','patcherr=08',OUT)
    masks=(OUT/'masks/mask.trace').read_text().splitlines()
    assert '2700 14 265 00' in masks and '2703 249 289 1e' in masks
    report=dict(edition=1143,prior_blanking_transition=blank,baseline=1142,archives={},arm=arm,board=board,menu=menu,
        mask_writes=[r for r in masks if r.split()[0] in ('1800','2100','2700','2703')],
        alternate_plane_rejected=True,
        display=display,guard=guard,gameplay_roundtrips=[trial],
        scope='NMI seed, native SAVE/STOP/cold LOAD, same PPU pins to both capture circuits, separately linked ARM, FAT and SNES menu tests.')
    archives(report,PRIOR,OUT,prior,{'nes-b16e.bi3':image},'nes-cart1143')
    for mode,item in report['archives'].items():
        old=prior['archives'][mode]['files']
        assert set(old)==set(item['files'])
        assert {f for f in old if old[f]!=item['files'][f]}=={'firmware.stm','nes-b16e.bi3'}
        assert not any('restore' in f.lower() or f.lower().endswith(('.nes','.nsv','.sav')) for f in item['files'])
    (ROOT/'analysis/nes-cart1143.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1:]:
        for key in sys.argv[1:]:detail(key)
    else:package()
