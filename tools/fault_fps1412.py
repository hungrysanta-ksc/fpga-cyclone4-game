# SPDX-License-Identifier: MIT
"""Inject faults after a valid input commit. Check the independent planner."""
from reveal_fps1412 import ref,parts,BASE,OUT
from check_fps1412 import ARM
import json,struct

def run(root,mode,case):
    solid=case.startswith('tag')
    source=parts('u1583' if solid else 'u1862')
    def inject(key,m,writer,out,video):
        def field(k):return m.state+m.layout['nes_native165'][k]
        if solid:
            # This includes the 33rd (normally clipped) column.
            i=32 if case=='tag33' else 0
            m.u.mem_write(field('maps')+i*2,b'\xff\x3f')
        else:
            addr=field('objects')
            n=len(source[2])
            objs=struct.unpack(f'<{n}Q',m.u.mem_read(addr,n*8))
            def make(rank,top,mask=255):
                v=objs[6]
                v&=~((511<<13)|(7<<32)|(7<<46)|(255<<38))
                return v|(top<<13)|((rank&7)<<32)|((rank>>3)<<46)|(mask<<38)
            if case=='duplicate':items=[make(0,20),make(0,20)]
            elif case=='ninth':items=[make(i,20) for i in range(9)]
            elif case=='evaluation':
                items=[make(i,20,1<<(i%8)) for i in range(32)]+[make(32,20)]
            elif case=='offscreen':items=[make(0,217)]
            elif case=='flip':
                items=[make(i,216)^(1<<37) for i in range(8)]
            else:raise ValueError(case)
            m.u.mem_write(addr,struct.pack(f'<{len(items)}Q',*items))
            m.u.mem_write(field('counts')+4,struct.pack('<H',len(items)))
        return lambda scroll,geometry:{}
    return ref.execute(root,mode,'kuro',source,CARTS=ref.CARTS,GAMES=ref.GAMES,inspect_frame=inject)

if __name__=='__main__':
    results={}
    for mode in ('debug','release'):
        results[mode]={}
        for case,err in dict(tag=6,tag33=6,duplicate=10,ninth=10,evaluation=12,offscreen=10,flip=0).items():
            row=run(ARM,mode,case)
            print(mode,case,row,flush=True)
            assert bool(row['valid'])==(err==0) and row['error']==err
            if case=='flip':assert row==run(BASE,mode,case)
            results[mode][case]=row
    assert results['debug']==results['release']
    (ARM/'faults.json').write_text(json.dumps(results,indent=2))
