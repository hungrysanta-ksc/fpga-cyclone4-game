"""Bind both complete SD images to the TFROM clipping and post-start state tests."""
import json
from collections import Counter
from prepare_cart1131 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1131 import scene
from package_cart1104 import package,passed
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    old=passed('old-'+key,'PASS replay normal=',OUT)
    assert 'valid=0' in old[-1]
    replay=passed(f'replay-1131-{key}','PASS replay normal=',OUT)
    assert replay[-1]=='PASS replay normal=224 blank=0 raw=0 clip=224 valid=1'
    parts=fields(key,OUT=OUT,edition=1131)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    pattern=rom("avengers").read_bytes()[16+131072:]
    assert len(pattern)==131072
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        r=execute(OUT,mode,key,parts,CARTS=CARTS,GAMES={key:GAMES["avengers"]},inspect_frame=hook)
        assert r['valid'] and r['mask']==0x1a and r['plans'] and r['reconstructed_mismatches']==0,r
        plans[mode]=r
    assert plans['debug']==plans['release']
    return dict(before=old,planner=plans,replay=replay,reference_pixels=picture(OUT,key))


def verify():
    for folder in ('test','nes2','nes3','nes4'):
        f='audit'+('' if folder=='test' else '-'+folder)+'.json'
        before,after=[json.loads((p/f).read_bytes()) for p in (PRIOR,OUT)]
        def signatures(rows):
            return Counter((r['crc32'],r['header_id'],r['result']) for r in rows)
        assert not signatures(before)-signatures(after)
        assert all(r['prior_id']==r['header_id'] for r in after)
    b=OUT/'tf'
    from play_cart1131 import BASE
    changed={p.relative_to(b).as_posix() for p in b.rglob('*') if p.is_file()
             and p.read_bytes()!=(BASE/'tf'/p.relative_to(b)).read_bytes()}
    assert changed=={'nes_native_raster181.sv','sink-program.hex'},changed
    for key,frame in [('intro',150),('avengers',1800)]:
        for offset,path in enumerate((OUT,OUT/'following')):
            row=(path/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()
            assert int(row[0])==frame+offset and int(row[8])==0x1a
    masks=Counter(int(line.split()[2]) for line in (OUT/'masks.txt').read_text().splitlines())
    assert masks=={26:86,0:4}
    windows=json.loads((OUT/'windows.json').read_bytes())
    for mode in ('debug','release'):
        counts=Counter(x['capture'] for k,x in windows.items() if k.startswith(mode+'/'))
        assert counts==dict(same_as_old_tf=12,coupled_mask=13,sprite_left_required=11,
                            same_as_new_tf=4,separate_bits=6)
    old=passed('old-usa','PASS replay normal=',OUT)
    new=passed('replay-1131-usa','PASS replay normal=',OUT)
    assert old==new and 'valid=1' in new[-1]
    def records(name):
        return [l for l in (OUT/(name+'-vsim.log')).read_text(errors='replace').splitlines() if l.startswith('# WORD ')]
    words=records('old-usa')
    assert words and words==records('replay-1131-usa')
    assert 'PASS 4096 files, 4096 mapper numbers' in (OUT/'check.log').read_text(errors='replace')
    return dict(scenes={key:render(key) for key in ('intro','avengers')},mask_samples=masks,
                usa=dict(replay=new,matching_words=len(words)),previous_images=windows)

if __name__=='__main__':
    package(edition=1131,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'avengers':'Captain America U, waterfall stage, NMI 1800'},
            replace_boards=True,register_pass='PASS MMC3',collections=('test','nes2','nes3','nes4'),
            extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
