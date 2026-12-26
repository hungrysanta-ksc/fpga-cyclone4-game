# SPDX-License-Identifier: MIT
"""Force a sprite through a folded row. Compare raw fallback and a full map."""
from verify_fps1378 import ref, inspect, OUT, BASE
from pathlib import Path
import json,sys

def exercise(fw,mode,key,parts):
    name='kuro'
    pattern=bytearray(ref.rom(name).read_bytes()[16+2**19:]*2)
    pattern[:4096]=ref.pattern(key)
    images={}
    draw=inspect({name:bytes(57344)},pattern,explicit_alt=True,reconstructed=images)
    def attach(k,m,w,out,video):
        finish=draw(k,m,w,out,video)
        def check(scroll,geo):
            r=finish(scroll,geo)
            r.pop('reconstructed_mismatches')
            r['objects']=m.u.mem_read(out+video['objects'],1)[0]
            return r
        return check
    r=ref.execute(fw,mode,name,parts,CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=attach)
    assert r['valid'] and r['reconstructed_pixels']==57344
    return r,images[name]

def main(fw):
    tests={}
    for case in ('single','first','last','full','cross'):
        key='u849' if case=='full' else 'u2985'
        parts=ref.part(key)
        y,= [i for i,v in enumerate(parts[4]) if v>>49&1]
        if case in ('first','last'):parts[7][0 if case=='first' else -1]^=1
        if case=='full':
            # Split one row into two, keeping all referenced tags in range.
            parts[1][8]=parts[1][7]
        if case=='cross':
            # A single full-coverage sprite from the ROM across y-3..y+4.
            v=parts[2][0]
            parts[2]=[(v&~((511<<13)|(255<<38)))|((y-3)<<13)|(255<<38)]
        a,old=exercise(BASE,'debug',key,parts)
        b,new=exercise(fw,'debug',key,parts)
        assert (b,new)==exercise(fw,'release',key,parts)
        assert old==new and a['raw_output']==1
        assert b['raw_output']==int(case in ('first','last','full')),b
        if case=='full':assert b['groups']==32
        if case=='cross':
            assert b['objects']==1
            assert set(new[y*256:(y+1)*256])=={parts[5][0]}
        tests[case]=b
        print(case,b,flush=True)
    (fw/'guards.json').write_text(json.dumps(tests,indent=2))
if __name__=='__main__':main(OUT/sys.argv[1])
