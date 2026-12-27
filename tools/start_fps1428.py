# SPDX-License-Identifier: MIT
"""Measure CS1 reset -> release marker -> ready -> map select -> final consume."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

import consumer_galaga1310 as cpu
from prepare_fps1428 import OUT, OLD, RTL, TREE, ARM, BASE, consumer
from verify_fps1416 import stream
from verify_fps1371 import layout
from wire_galaga1304 import Trial


def start(job):
    variant, i = job
    folder = OUT/'center-start'/f'{variant}-{i}'
    folder.mkdir(parents=True,exist_ok=True)
    fw = BASE if variant == 'old' or variant.isdigit() else ARM
    sink = (OLD if variant=='old' else RTL)/TREE/'sink-program.hex'
    if variant.isdigit():
        sink = folder/'candidate.hex'
        sink.write_bytes(consumer(int(variant)).hex('\n').encode())
    def observe(s):
        return s+"""
cb(w,0x7000,0x7000,function(a,v) event("stage",v) end)
cb(w,0x2107,0x2107,function(a,v) event("mapbase",v) end)
"""
    with patch.object(cpu,'Trial',Trial):
        stats=cpu.run(fw,'debug',stream('closed')[:2],layout(fw,'debug'),folder,
                      sink=sink,board=0x81,instrument=observe,skew=i*640)
    events=[q.split() for q in (folder/'events').read_text().splitlines()]
    stages={int(q[3]):q for q in events if q[0]=='stage'}
    ready=stages[3]
    ack=stats[0]['final']
    show,=[q for q in events if q[0]=='mapbase' and int(ready[1])<int(q[1])<ack]
    assert 225<=int(show[2])<=246 and 225<=stats[0]['line']<=261
    assert (65 in stages)==(variant!='old') and 225 not in stages
    marker=stages.get(65)
    if marker:
        assert int(stages[1][1])<int(marker[1])<int(ready[1])
    return dict(skew=i*640,release_line=int(marker[2]) if marker else None,ready_line=int(ready[2]),
                show_line=int(show[2]),ack_line=stats[0]['line'],
                marker_to_ready_ms=round((int(ready[1])-int(marker[1]))/21477.27,4) if marker else None,
                ready_to_ack_ms=round((ack-int(ready[1]))/21477.27,4))


if __name__=='__main__':
    sweep='sweep' in sys.argv
    variants=['2800','3300','4700','5300','5700','6000','6200','6500','6800'] if sweep else ['old','locked']
    with ProcessPoolExecutor(3) as pool:
        results={v:list(pool.map(start,[(v,i) for i in range(1 if sweep else 16)])) for v in variants}
    (OUT/('sweep.json' if sweep else 'center-start.json')).write_text(json.dumps(results,indent=2))
    for v,rows in results.items():
        print(v,[(x['release_line'],x['ready_line'],x['show_line'],x['ready_to_ack_ms']) for x in rows])
