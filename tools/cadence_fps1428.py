# SPDX-License-Identifier: MIT
"""Sweep the phase of BEGIN, not the observation of ACK, on real scroll packets."""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

from prepare_fps1428 import ARM, OUT, RTL, TREE
from measure_fps1427 import source, blocks, WINDOWS
import replay_fps1418 as driver

# The three measured D1 leads at generation 1483 are about 1, 2 and
# 12 ms. Use a common 11 ms for reception + plan, plus intermediate
# and late cases. These are sensitivity trials, not hardware timings.
LEADS = (1000,2100,3500,4500,5500,6500,8000,11000,11900,13000)


def samples(first):
    return [blocks(source(n)[0],generation=g) for g,n in
            enumerate(range(first,first+40,2),1)]


def trial(job):
    start,lead=job
    run=driver.cpu.run

    def cs1(*args,**kwargs):
        kwargs['board']=0x81
        return run(*args,**kwargs)

    with patch.multiple(driver,root=lambda _:ARM,scenes=samples,OUT=OUT/'center',RTL=RTL,TREE=TREE), \
         patch.object(driver.cpu,'run',cs1):
        key,rows=driver.test((start,'locked',11000+lead,12),charge_preseal=True)
    assert len(rows)==18
    displays=[r['line'][0] for r in rows]
    result=dict(lead_us=lead,intervals=[r['vb'] for r in rows],max_show_line=max(displays),
                max_ack_line=max(r['ack_line'] for r in rows))
    print(start,lead,result,flush=True)
    return key,result


if __name__=='__main__':
    jobs=[(start+offset,lead) for start,_ in WINDOWS for offset in (0,1) for lead in LEADS]
    with ProcessPoolExecutor(3) as pool:
        result=dict(pool.map(trial,jobs))
    (OUT/'center/cadence.json').write_text(json.dumps(result,indent=2))
