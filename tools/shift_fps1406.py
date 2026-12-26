# SPDX-License-Identifier: MIT
"""Use overlapping u3335..3347 data as an additional late-window control."""
from prepare_fps1406 import OUT,RTL,TREE,shutil
import json
def setup():
    src=OUT.parent/'nes-window1403/bus'
    dest=OUT/'shifted'
    changes=[str(p.relative_to(RTL/TREE)) for p in (RTL/TREE).rglob('*') if p.is_file()
             and p.read_bytes()!=(src/TREE/p.relative_to(RTL/TREE)).read_bytes()]
    assert changes==['sink-program.hex']
    data={}
    for i in [*range(3339,3348,2),3351]:
        for k,blocks in json.loads((src/f'u{i}/d1.json').read_bytes()).items():
            data.setdefault(k,blocks)
    (dest/'wide1').mkdir(exist_ok=True,parents=True)
    (dest/'u3347').mkdir(exist_ok=True)
    for k in data:
        for f in (k+'-slots.txt',k+'-vsim.log','replay-1117-'+k+'-vsim.log'):
            shutil.copyfile(src/'wide1'/f,dest/'wide1'/f)
    for src2,n in ((OUT/'bus',3343),):
        path=src2/f'u{n}/d1.json'
        if not path.exists():continue
        for k,blocks in json.loads(path.read_bytes()).items():
            if k in data:
                # Generations are relative to each input window and
                # reissued by flow.frames. Compare every other byte.
                for i,((_,left),(_,right)) in enumerate(zip(data[k],blocks,strict=True)):
                    a,b=bytes.fromhex(left),bytes.fromhex(right)
                    assert len(a)==len(b)
                    j=0
                    while j<len(a):
                        assert a[j:j+2]==b[j:j+2]
                        tag=int.from_bytes(a[j:j+2],'big')
                        stop=len(a) if tag==65535 else j+4+[2,1,7,5,7,1,2,8][tag>>13]
                        assert a[j+4:stop]==b[j+4:stop] and stop<=len(a),(k,i,j)
                        j=stop
                continue
            data[k]=blocks
            for f in (k+'-slots.txt',k+'-vsim.log','replay-1117-'+k+'-vsim.log'):
                shutil.copyfile(src2/'wide1'/f,dest/'wide1'/f)
    for n in (3347,3349,3351):
        (dest/f'u{n}').mkdir(exist_ok=True)
        (dest/f'u{n}/d1.json').write_text(json.dumps(data))
def mixed():
    # Replay two input-spacing sensitivities with the same measured D1
    # records. Preserve the original dirty masks until flow.frames().
    dest=OUT/'mixed'
    (dest/'wide1').mkdir(exist_ok=True,parents=True)
    data={}
    for src,n in ((OUT/'bus',3344),(OUT/'shifted',3351)):
        for k,blocks in json.loads((src/f'u{n}/d1.json').read_bytes()).items():
            assert k not in data
            data[k]=blocks
            for f in (k+'-slots.txt',k+'-vsim.log','replay-1117-'+k+'-vsim.log'):
                shutil.copyfile(src/'wide1'/f,dest/'wide1'/f)
    for n in (3349,3351):
        (dest/f'u{n}').mkdir(exist_ok=True)
        (dest/f'u{n}/d1.json').write_text(json.dumps(data))

if __name__=='__main__':
    setup()
    if (OUT/'bus/u3344/d1.json').exists():mixed()
