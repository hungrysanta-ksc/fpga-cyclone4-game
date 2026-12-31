# SPDX-License-Identifier: MIT
"""Replay physical collector results with the corresponding linked ARM selector."""
from rtl_fps1470 import OUT, KEYS, REVIEW
from check_battle1467 import c,b
from plan_cart1106 import fields,blocks
from functools import partial
from unittest.mock import patch
import json,sys


def check(root,k,pattern,pix,selector=None):
    ids=json.loads((root/'selectors.json').read_text())
    chip=next(int(i) for i,v in ids.items() if v==k) if selector is None else selector
    assert ids[str(chip)]==k
    p=fields(k,OUT=OUT,edition=1338)
    assert len(p[4])==224
    empty=[y for y,line in enumerate(p[4]) if line>>43&1]
    for y in empty:
        assert not (p[4][y]>>49&1) and set(pix[y*256:y*256+256])=={p[5][0]}
    wide='[17:0] maps[' in (REVIEW/k/'board/nes_native_compact181.sv').read_text()
    assert wide==(k in ['v4c','jbr','m5a','x5u','m12'])
    hashes=[]
    for mode in ['debug','release']:
        a=c.Trial(root,mode,c.layout(root,mode))
        with patch.object(c,'picture',b.fold),patch.object(c.video,'upload',b.masked),patch.object(c.video,'blocks',partial(blocks,wide=wide)):
            hashes.append(c.play(a,chip,[(p,pattern,pix)],False,dirty_pages=[255])['pixels_sha256'])
    assert hashes[0]==hashes[1]==json.loads((root/'debug-checks.json').read_text())[str(chip)][0]
    print('PASS',k,chip,len(empty),len(p[7])//256,flush=True)
    return dict(selector=chip,certificates=len(empty),raw=len(p[7])//256,pixels=hashes[0])


if __name__=='__main__':
    root=OUT/sys.argv[1]
    _,pat,pix=b.pose('old',675,'fixed')
    for k in sys.argv[2:] or KEYS:
        result=check(root,k,pat,pix)
        (root/(k+'-pins.json')).write_text(json.dumps(result,indent=2))
