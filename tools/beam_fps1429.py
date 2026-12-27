# SPDX-License-Identifier: MIT
"""Relative sweep with the same 1428 CS1 ROM, boot phase and SPI cost."""
import json
import shutil
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

import beam_fps1428 as beam
from series_fps1429 import extra, WRAPS
from prepare_fps1429 import ARM, BASE, OUT, RTL, TREE


def measure(job):
    edition,key,offset=job
    directory=OUT/str(edition)
    with extra(),patch.multiple(beam,ARM=BASE if edition==1428 else ARM, RTL=directory):
        k,r=beam.measure((key,offset))
    print(edition,k,r['intervals'],r['max_show'],flush=True)
    return str(edition)+'-'+k,r


if __name__=='__main__':
    jobs=[]
    for edition in (1428,1429):
        target=OUT/str(edition)/TREE
        target.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(RTL/TREE/'sink-program.hex',target/'sink-program.hex')
        for start,_ in WRAPS:
            for phase in (0,1):
                first=start+phase+(0 if start==1038 else 6)
                jobs.extend((edition,first,off) for off in (0,-500,500))
    with ProcessPoolExecutor(3) as pool:
        results=dict(pool.map(measure,jobs))
    (ARM/'beam.json').write_text(json.dumps(results,indent=2))
