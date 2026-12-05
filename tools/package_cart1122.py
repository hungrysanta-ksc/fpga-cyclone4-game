"""Compare the released plans to PPU samples and bind the existing MMC3 image to the ZIPs."""
import json,struct
from play_cart1122 import FRAMES
from prepare_cart1122 import OUT,PRIOR,CARTS,ARGS,GAMES,rom,ROUTES
from test_cart1122 import scene
from package_cart1104 import passed,package
from package_cart1113 import picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def render(key):
    replay=passed(f'replay-1122-{key}','PASS replay normal=',OUT)
    assert replay[-1].endswith('valid=1')
    parts=fields(key,OUT=OUT,edition=1122)
    samples=(s.split() for s in (OUT/(key+'-pins.txt')).read_bytes().splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    assert len(pixels)==57344
    _,p,c,_=CARTS[GAMES[key][0]]
    pattern=rom(key).read_bytes()[16+2**p:]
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
    key='genjin'
    for path,n in ((OUT,FRAMES[key]),(OUT/'following',FRAMES[key]+1)):
        assert (path/(key+'.trace')).read_bytes().startswith(f'{n} '.encode())
    for suffix in ('','-nes2','-nes3'):
        path='audit'+suffix+'.json'
        before,after=[json.loads((base/path).read_bytes()) for base in (PRIOR,OUT)]
        assert [(v['crc32'],v['header_id'],v['result']) for v in before]==[
            (v['crc32'],v['header_id'],v['result']) for v in after]
    rows=json.loads((OUT/'audit-nes4.json').read_bytes())
    refs=json.loads((OUT/'reference.json').read_bytes())
    assert {r['crc32'] for r in rows}==set(refs) and len(rows)==9
    assert all(not r['prior_id'] for r in rows)
    assert [r['crc32'] for r in rows if r['header_id']]==['7a03f696']
    raw=(OUT/(key+'-raw.trace')).read_bytes().rsplit(b'BANKTRACE',1)[1]
    mirror=set()
    for frame,addr,cpu,bus in struct.iter_unpack('<HHBB',raw):
        if addr&0xe001==0xa000:mirror.add(cpu&1)
    assert mirror=={0,1}
    for row in rows:
        r=refs[row['crc32']]
        assert r['frames']==1200
        if 'variant' in r:
            assert r['variant']['frames']==r['without_db']['frames']==1200
    # The original mapper 2 hack writes the fixed last byte, not a conflicts-safe table.
    trace=(OUT/'momo-raw.trace').read_bytes()
    assert trace.startswith(b'4200 ') and refs['69a50c6b']['without_db']['enabled']>0
    events=list(struct.iter_unpack('<HHBB',trace.rsplit(b'BANKTRACE',1)[1]))
    last=rom('momo').read_bytes()[-1]
    assert last==193 and all(a==65535 and r==last for _,a,v,r in events)
    incompatible=sum(bool(v&~r&15) for _,a,v,r in events)
    assert incompatible and any(v==7 for _,_,v,r in events)
    return dict(mirror=sorted(mirror),momo=dict(writes=len(events),conflict_changes=incompatible,
                fixed_byte=last,reference_frame=4200),**render(key))


if __name__=='__main__':
    package(edition=1122,PRIOR=PRIOR,scene=scene,ARGS=ARGS,OUT=OUT,CARTS=CARTS,GAMES=GAMES,
            descriptions={'genjin':'FC Genjin, stage 1 after Start, NMI 1620'},reuse_fit=ROUTES,
            collections=('test','nes2','nes3','nes4'),extra=verify())
