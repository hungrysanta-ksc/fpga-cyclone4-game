"""Pick representative states, verify source alignment and separate three failure boundaries."""
from collections import defaultdict
from hashlib import sha256
import json
from PIL import Image
from package_cart1113 import compare_picture
from plan_cart1106 import fields,execute
from check_tenchi1071 import inspect_plans

def index(root,game):
    directory=root/'screen'/game
    summary=json.loads((directory/'summary.json').read_bytes())
    hashes=(directory/'hashes.txt').read_text().splitlines()
    assert len(hashes)+summary['first_index']==summary['events']==7212
    assert sha256(''.join(hashes).encode()).hexdigest()==summary['digest']
    stats=[list(map(int,s.split())) for s in (root/(game+'.stats')).read_text().splitlines()]
    assert [r[0] for r in stats]==list(range(7212))
    live={}
    records=(root/('play-'+game+'.trace')).read_bytes().split(b'END_FIRST_NMI')
    assert not records[-1]
    for data in records[:-1]:
        frame=int(data.split(b' ',1)[0])
        assert frame not in live
        live[frame]=data
    groups=defaultdict(list)
    missing=[];unaligned=[];paired=[]
    for sec in range(1,121):
        name=game+str(sec)
        frames=[folder/(name+'.trace') for folder in (root,root/'following')]
        if sec*60 not in live or sec*60+1 not in live:
            missing.append(sec);continue
        rows=[]
        for i,f in enumerate(frames):
            data=f.read_bytes()
            row=list(map(int,data.split(b'\n',1)[0].split()))
            assert row[0]==60*sec+i and data==live[row[0]]
            rows.append(row)
            png=f.with_suffix('.png')
            assert data.endswith(png.read_bytes())
            digest=sha256(Image.open(png).convert('RGB').tobytes()).hexdigest()
            if digest!=hashes[row[0]-summary['first_index']]:
                unaligned.append(row[0])
        r=rows[0]
        # Display mode, mirroring, IRQ, PRG page, fine scroll and CHR pages.
        # Mapper adapters supply the last fields in a common NMI record.
        signature=tuple(r[7:9]+[r[10],r[13],r[14],r[15]>>12]+r[19:])
        groups[signature].append(sec)
        paired.append(sec)
    # Short-lived layouts get their first midpoint. Recheck layouts after
    # returning from another scene, and after ten seconds of sustained play.
    picks=[];returns=[]
    for samples in groups.values():
        picks.append(samples[min(10,len(samples)//2)])
        for a,b in zip(samples,samples[1:]):
            if b>a+1 and any(a<t<b for t in paired):
                returns.append(b);break
    return dict(summary,paired=len(paired),missing_seconds=missing,unmatched_frame_indices=unaligned,
                register_profiles=len(groups),representatives=sorted(picks),revisited=sorted(returns),
                mapper_writes=sum(r[6] for r in stats),ppu_writes=sum(r[7] for r in stats))
def render(root,key,edition,firmware,carts,game,pattern):
    log=(root/f'replay-{edition}-{key}-vsim.log').read_text(errors='replace')
    assert '# Errors: 0,' in log and '# PASS replay' in log
    capture=next(s for s in log.splitlines() if s.startswith('# CAPTURE '))
    if 'valid=1 errors=0000000' not in capture:
        return dict(status='capture_rejected',capture=capture)
    parts=fields(key,OUT=root,edition=edition)
    pins=(root/(key+'-pins.txt')).read_bytes()
    samples=map(bytes.split,pins.splitlines())
    pixels=bytes(int(c,16) for _,_,y,x,c in samples if 8<=int(y,16)<232 and 2<=int(x,16)<258)
    n,diff=compare_picture(root,key)
    assert len(pixels)==n==57344
    plans={}
    for mode in ('debug','release'):
        hook=inspect_plans({key:pixels},pattern,explicit_alt=True)
        plans[mode]=execute(firmware,mode,key,parts,CARTS=carts,GAMES={key:game},inspect_frame=hook)
    status='reference_diff' if diff else 'match'
    if any(not r['valid'] or not r['plans'] for r in plans.values()):status='planner_rejected'
    elif plans['debug']!=plans['release'] or any(r['reconstructed_mismatches'] for r in plans.values()):status='output_diff'
    return dict(status=status,capture=capture,reference_pixels=n,reference_diff=len(diff),
                differing_lines=sorted(set(y for x,y,c,rgb in diff)),plans=plans,pin_sha256=sha256(pins).hexdigest())
