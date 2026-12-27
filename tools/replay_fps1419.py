# SPDX-License-Identifier: MIT
from prepare_fps1419 import OUT,ARM,BASE,RTL,TREE
from unittest.mock import patch
import replay_fps1418 as previous
from concurrent.futures import ProcessPoolExecutor
import json,sys

def profile(k):
    return BASE if k=='measured' else OUT/k

def one(job):
    with patch.multiple(previous,root=profile,OUT=OUT):
        return previous.test(job)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for k in sys.argv[1:]:
            result=dict(pool.map(one,[(s,k,h,o) for s in ('entry','wipe','eight','walk','late')
                               for h,o in ((4000,4),(9000,8),(13000,12),(17000,16))]))
            (OUT/f'timed-{k}.json').write_text(json.dumps(result,indent=2))
            print('PASS',k)
