# SPDX-License-Identifier: MIT
"""Exercise selection and saves with the linked 1463 images in a temporary FAT model."""
import json,sys
from unittest.mock import patch
from spi_fps1463 import BASE,OUT,ARM,LONG
from prepare_fps1463 import routes
from targets_cart1457 import Machine,fat16,route,classify
from nes_library1458 import index,save,rom
from check_cart1459 import games,crcs
import check_fps1408 as linked
import state_cart1459 as slots
from check_boards1312 import debug_first_data
from check_surom1085 import state

def audit():
    roots=[root/mode/'link/src' for root in (BASE/'trial',ARM) for mode in ('debug','release')]
    roots.extend(root/'debug/link/src' for root in (LONG,OUT/'control'))
    m=[Machine(r,fat16()) for r in roots]
    paths=routes(roots[0])
    selected=set()
    skipped=accepted=0
    for key,(_,files) in index().items():
        raw=files[0].read_bytes()
        ids={classify(c,raw[:16],len(raw)) for c in m}
        assert len(ids)==1
        chip=ids.pop()
        if not chip:
            skipped+=1
            continue
        assert {route(src,raw) for src in roots}=={(chip,paths[chip])}
        selected.add(paths[chip])
        accepted+=1
    assert len(selected)==42
    print('routes',len(selected),accepted,skipped,flush=True)
    (OUT/'selection.json').write_text(json.dumps(dict(boards=len(selected),accepted=accepted,skipped=skipped,profiles=len(m))))

def test():
    crc=crcs['mother']
    chip,name,words=games['mother']
    with patch.multiple(linked,GAMES=games,rom=lambda game:rom(crcs[game])):
        linked.check(ARM,'mother',trace=True)
    for root,mode in [(ARM,'debug'),(ARM,'release'),(LONG,'debug'),(OUT/'control','debug')]:
        if root!=ARM:
            assert debug_first_data(root,rom(crc).read_bytes(),chip,'/sd2snes/nes-191.bi3')[-1]==0x61
        with patch.object(slots,'ARM',root):
            slots.load_mother(save(crc,0,2),mode)
        assert state(chip,crc,0xa0000,words*8,root=root,mode=mode,has_battery=True,
                     header_battery=True,check_lengths=True)==words*8
        print('PASS',root.name,mode,'state',words,flush=True)

if __name__=='__main__':
    if 'state' in sys.argv:test()
    if 'routes' in sys.argv:audit()
