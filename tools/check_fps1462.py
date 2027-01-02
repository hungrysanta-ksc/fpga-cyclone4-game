# SPDX-License-Identifier: MIT
"""First data, retail menu return and loader flags on the linked ARM pair."""
import json,sys,re
from unittest.mock import patch
from prepare_fps1462 import ARM,TARGETS,OUT
from nes_library1458 import index
from targets_cart1457 import route
import check_fps1408 as linked

def check(key):
    names=json.loads((OUT/'samples.json').read_bytes())[key]
    if key=='sxu':names=[s for s in names if s.startswith('Final Fantasy II (')]
    if key=='chrram':names=[s for s in names if s.startswith('Final Fantasy III (J)')]
    path,= [paths[0] for _,paths in index().values() if paths[0].name==names[0]]
    chip,board=route(ARM/'debug/link/src',path.read_bytes())
    assert board==key
    text=(OUT/key/'board/nes_checkpoint_spi.sv').read_text()
    if key in ('m5j','m5w'):
        ends=list(map(int,re.findall(r"26'd([0-9]+)",next(line for line in text.splitlines() if 'state_end=BASE' in line))))
        words=ends[int(chip==0xb9)]//2
    else:words=int(re.search(r'\bWORDS\s*=\s*(\d+)',text)[1])
    game='mother' if key=='191' else key
    with patch.multiple(linked,GAMES={game:(chip,key,words)},rom=lambda _:path):
        linked.check(ARM,game,trace=True)
    print(key,path.name,flush=True)

if __name__=='__main__':
    bad=[]
    for k in sys.argv[1:] or ['191']+[k for k in TARGETS if k not in ('191','chrram-debug')]:
        try:check(k)
        except Exception as e:
            import traceback
            traceback.print_exc()
            bad.append(k)
    if bad:raise ValueError(bad)
