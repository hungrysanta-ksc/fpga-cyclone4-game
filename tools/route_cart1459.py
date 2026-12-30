# SPDX-License-Identifier: MIT
from prepare_cart1459 import BASE,ARM,OUT
from nes_library1458 import index,rom
from targets_cart1457 import Machine,fat16,route,classify
import json
from zipfile import ZipFile

def audit():
    modes=('debug','release')
    roots=[root/mode/'link/src' for root in (BASE/'repeat',ARM) for mode in modes]
    machines=[Machine(r,fat16()) for r in roots]
    accepted=skipped=0
    names=set()
    for crc,(identity,paths) in index().items():
        raw=paths[0].read_bytes()
        ids=[classify(m,raw[:16],len(raw)) for m in machines]
        before,after=ids[0],ids[2]
        assert ids==[before,before,after,after],hex(crc)
        assert before==after or (before==0 and after==0xc9),hex(crc)
        if not after:
            skipped+=1
            continue
        pair=[route(src,raw) for src in roots[2:]]
        assert pair[0]==pair[1] and pair[0][0]==after,hex(crc)
        if before:
            assert route(roots[0],raw)==pair[0],hex(crc)
        else:
            assert pair[0][1]=='v4c'
        names.add(pair[0][1])
        accepted+=1
    with ZipFile(BASE/'handoff/NES-1458-DEBUG-SD-ROOT.zip') as z:
        known={p[12:-4] for p in z.namelist() if p.startswith('sd2snes/nes-') and p.endswith('.bi3')}
    assert len(known)==41 and names<=known|{'v4c'}
    raw=rom(0xfa9d87c).read_bytes()
    for i,delta in [(8,0x30),(6,2),(10,0x70),(11,7),(5,0x20)]:
        head=bytearray(raw[:16])
        head[i]^=delta
        for m in machines[2:]:
            assert classify(m,head,len(raw))!=0xc9
    result=dict(accepted=accepted,skipped=skipped,profiles=len(names),previous_routes_changed=0)
    print(result)
    (OUT/'routes.json').write_text(json.dumps(result))

if __name__=='__main__':
    audit()
