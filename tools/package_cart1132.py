"""Bind both complete SD images to the TFROM CHR timing and post-start state tests."""
import json
from collections import Counter
from prepare_cart1132 import OUT,PRIOR,CARTS,ARGS,GAMES,rom
from test_cart1132 import scene
from package_cart1104 import package,passed
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1132-{key}','PASS replay normal=',OUT)
    assert replay[-1]=='PASS replay normal=224 blank=0 raw=0 clip=224 valid=1'
    parts=fields(key,OUT=OUT,edition=1132)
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
    return dict(planner=plans,replay=replay,reference_pixels=picture(OUT,key))


def verify():
    for folder in ('test','nes2','nes3','nes4'):
        f='audit'+('' if folder=='test' else '-'+folder)+'.json'
        before,after=[json.loads((p/f).read_bytes()) for p in (PRIOR,OUT)]
        def signatures(rows):
            return Counter((r['crc32'],r['header_id'],r['result']) for r in rows)
        assert not signatures(before)-signatures(after)
        assert all(r['prior_id']==r['header_id'] for r in after)
    b=OUT/'tf'
    BASE=PRIOR
    changed={p.relative_to(b).as_posix() for p in b.rglob('*') if p.is_file()
             and p.read_bytes()!=(BASE/'tf'/p.relative_to(b)).read_bytes()}
    assert changed=={'rtl/nes.v','rtl/ppu.sv','nes_rom_service.sv'},changed
    for key,frame in [('intro',150),('avengers',1800)]:
        for offset,path in enumerate((OUT,OUT/'following')):
            row=(path/(key+'.trace')).read_bytes().split(b'\n',1)[0].split()
            assert int(row[0])==frame+offset and int(row[8])==0x1a
    masks=Counter(int(line.split()[2]) for line in (OUT/'masks.txt').read_text().splitlines())
    assert masks=={26:86,0:4}
    edge={}
    for phase in ('','-phase2'):
        pair=[]
        for root in (PRIOR,OUT):
            name='edge-'+root.name+phase
            summary=passed(name,'PASS background ROM deadline matrix',OUT)
            log=(OUT/(name+'-vsim.log')).read_text(errors='replace').splitlines()
            cases=[l for l in log if l.startswith('# BG_EDGE ') and 'kind=0 ' in l]
            assert len(cases)==43
            failures=sum('fault=1' in l for l in cases)
            assert failures==(34 if root==PRIOR else 0)
            captures=log.count('# SNAP e20141490820a48c 0e3a280042323230')
            assert captures==(6 if root==PRIOR else 0)
            assert 'change=-1 contender=-2' in cases[0] and 'change=-1 contender=-1' in cases[1]
            assert 'wait=0 fault=0' in cases[1]
            bus=[l for l in log if l.startswith('# BUS change=-1 contender=-2 ')]
            assert bus[0].endswith('tick=4 grant=1 key=20a484 reply=1 tag=000301')
            if root==OUT:
                assert len(bus)==2 and bus[1].endswith('tick=9 grant=0 key=20a484 reply=1 tag=20a484')
                assert 'wait=3 fault=0' in cases[0] and all('fault=0' in l for l in cases)
                assert 'rejected=2 stops=1' in summary[-1]
            else:assert 'fault=1 same=1' in cases[0]
            pair.append(dict(board=root.name,trials=len(cases),failures=failures,exact_snapshots=captures,port=bus,with_cpu=cases[0],without_cpu=cases[1],summary=summary))
        edge[phase.lstrip('-') or 'phase1']=pair
    def records(path):
        return [l for l in path.read_text(errors='replace').splitlines() if l.startswith('# WORD ')]
    words=records(PRIOR/'replay-1131-usa-vsim.log')
    assert words and words==records(OUT/'replay-1132-usa-vsim.log')
    new=passed('replay-1132-usa','PASS replay normal=',OUT)
    assert 'valid=1' in new[-1]
    assert 'PASS 4096 files, 4096 mapper numbers' in (OUT/'check.log').read_text(errors='replace')
    return dict(scenes={key:render(key) for key in ('intro','avengers')},mask_samples=masks,
                usa=dict(replay=new,matching_words=len(words)),deadline=edge)

if __name__=='__main__':
    package(edition=1132,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'avengers':'Captain America U, waterfall stage, NMI 1800'},
            replace_boards=True,register_pass='PASS MMC3',collections=('test','nes2','nes3','nes4'),
            extra=verify(),reference_dir=OUT.with_name('nes-cart1122'))
