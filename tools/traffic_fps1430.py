# SPDX-License-Identifier: MIT
"""Feed identical scrolling input to different ARM board profiles.

This deliberately isolates the planner. Each input is Star Soldier data, not
a new physical run of the cartridges that select these other profiles.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from series_fps1429 import extra, WRAPS
from measure_fps1427 import replay
from prepare_fps1430 import ARM, BASE
from ring_fps1430 import ACTIVE


def check(job):
    chip,(a,b)=job
    # Cover both banks just before and after crossing row zero.
    result=[]
    with extra():
        for phase in (0,1):
            keys=range(a+phase,b,2)
            ref=list(replay(BASE,'debug',keys,chip))
            current=list(replay(ARM,'debug',keys,chip))
            assert current==list(replay(ARM,'release',keys,chip))
            for x,y in zip(ref,current,strict=True):
                assert x['slots']==y['slots'] and x['tiles']==y['tiles']
            def totals(rows):
                return {k:sum(row[k] for row in rows[2:]) for k in ('map','e1','e9','tiles')}
            before,after=totals(ref),totals(current)
            if chip in (0x81,0xa7):
                assert ref==current
            result.append(dict(first=keys[0],count=len(keys),prior=before,after=after))
    print(f'{chip:02x}',[(row['prior']['map'],row['after']['map']) for row in result],flush=True)
    return f'{chip:02x}',result


if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        jobs=[(c,w) for c in sorted(ACTIVE) for w in WRAPS]
        result={}
        for chip,rows in pool.map(check,jobs):
            result.setdefault(chip,[]).extend(rows)
    for chip,rows in result.items():
        assert sum(row['count'] for row in rows)==192
        before,after=[sum(row[key]['map'] for row in rows) for key in ('prior','after')]
        print(chip,before,after,flush=True)
        assert after==before if chip in ('81','a7') else after<before
    (ARM/'traffic.json').write_text(json.dumps(result,indent=2)+'\n')
