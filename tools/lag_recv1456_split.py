# SPDX-License-Identifier: MIT
"""Add a synthetic second HUD cut 30 or 31 rows after the captured one.

Use observed timing from example.json. This is a legal test sequence,
not a capture of a real results screen. Clone one BG map and replay its
top one or two lines. Since sprites do not touch that area on these
five poses, the original NES pixels give an independent exact oracle.
"""
from unittest.mock import patch
import json
import sys
import lag_recv1456 as core


def shifted(frame,edge):
    parts,pattern,pixels=frame
    assert len(parts[0])==30*33 and not parts[7]
    assert all((v>>13&511)+7<161 for v in parts[2])
    assert all(((v>>6&8191)//33)<161 for v in parts[3])
    p=[list(row) for row in parts]
    dx=edge-161
    assert dx in (1,2)
    assert p[1][161]==22*8
    p[0][23*33:23*33]=p[0][22*33:23*33]
    p[1][edge:]=[r+8 for r in p[1][161:224-dx]]
    p[4][edge:]=p[4][161:224-dx]
    assert len(p[0])==31*33 and len(p[1])==len(p[4])==224
    return p,pattern,pixels[:256*edge]+pixels[256*161:256*(224-dx)]


def exercise(edition,name,bind=None):
    original=core.bench.frame
    poses=(0,1,4,5,6)
    reports={}
    for edge in (162,163):
        def included(key):
            return shifted(original(f'lag{poses[int(key[-2:])]:02d}'),edge)
        suffix=str(edge)
        variants=[f'{v}_{edge}_{m}' for v,m in (('old',0),('old',2),('dual',0),('dual',2),('dual',18))]
        with patch.object(core.bench,'frame',included),patch.object(core,'COUNT',len(poses)):
            core.run(edition,name+suffix,variants,bind+suffix if bind else None)
        tests=json.loads((core.OUT/(name+suffix)/'result.json').read_bytes())
        prev=tests[f'old_{edge}_2']
        assert min(prev['errors'])>0
        assert prev['rgb_sha256']==tests[f'dual_{edge}_18']['rgb_sha256']
        assert tests[f'old_{edge}_0']['rgb_sha256']==tests[f'dual_{edge}_2']['rgb_sha256']
        assert len({r['feed'] for r in tests.values()})==1
        raw=core.OUT/((bind or name)+suffix)/f'dual_{edge}_0'
        for index in range(1,len(poses)+1):
            table=list(core.rows((raw/f'{index}.scroll').read_bytes()))
            cuts=[(y,v) for i,(_,y,n,h,v) in enumerate(table) if not i or table[i-1][-1]!=v]
            assert cuts==[(0,1023),(34,7),(129,14),(edge,183-edge)]
        reports[suffix]=dict(cuts=cuts,feed=prev['feed'],digest=prev['pixels_cgram'],program=tests[f'dual_{edge}_0']['program'],
                             pixels=prev['pixels_checked'],mismatch={k:r['errors'] for k,r in tests.items()},
                             latest_ack=max(max(r['show_lines']) for r in tests.values()))
    result=dict(synthetic=True,arm=edition,poses=poses,tests=reports,bind=bind)
    (core.OUT/(name+'.json')).write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':exercise(int(sys.argv[1]),*sys.argv[2:])
