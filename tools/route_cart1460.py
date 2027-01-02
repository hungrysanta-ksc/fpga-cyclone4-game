# SPDX-License-Identifier: MIT
from prepare_cart1460 import BASE,ARM,OUT
from nes_library1458 import index,rom
from targets_cart1457 import Machine,fat16,route,classify
import json
from zipfile import ZipFile

def audit():
    modes=('debug','release')
    roots=[root/mode/'link/src' for root in (BASE/'trial',ARM) for mode in modes]
    machines=[Machine(r,fat16()) for r in roots]
    accepted=skipped=0
    names=set()
    for crc,(identity,paths) in index().items():
        raw=paths[0].read_bytes()
        ids=[classify(m,raw[:16],len(raw)) for m in machines]
        before,after=ids[0],ids[2]
        assert ids==[before,before,after,after],hex(crc)
        assert before==after or (before==0 and after==0x9c and crc==0x592d3855),hex(crc)
        if not after:
            skipped+=1
            continue
        pair=[route(src,raw) for src in roots[2:]]
        assert pair[0]==pair[1] and pair[0][0]==after,hex(crc)
        if before:
            assert route(roots[0],raw)==pair[0],hex(crc)
        else:
            assert pair[0][1]=='x5u'
        names.add(pair[0][1])
        accepted+=1
    with ZipFile(BASE/'handoff/NES-1459-DEBUG-SD-ROOT.zip') as z:
        known={p[12:-4] for p in z.namelist() if p.startswith('sd2snes/nes-') and p.endswith('.bi3')}
    assert len(known)==42 and names==known
    raw=rom(0x592d3855).read_bytes()
    for i,delta in [(6,1),(6,2),(8,1),(5,0x10)]:
        head=bytearray(raw[:16])
        head[i]^=delta
        for m in machines[2:]:
            assert classify(m,head,len(raw))!=0x9c
    for m in machines[2:]:assert classify(m,raw[:16],len(raw)-1)!=0x9c
    result=dict(accepted=accepted,skipped=skipped,profiles=len(names),previous_routes_changed=0)
    print(result)
    (OUT/'routes.json').write_text(json.dumps(result))

if __name__=='__main__':
    audit()
