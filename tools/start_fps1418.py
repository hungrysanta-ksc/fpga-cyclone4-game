# SPDX-License-Identifier: MIT
"""Observe first display with a queued first frame at 16 reset offsets."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from stream_fps1417 import old_stream,Trial,layout
from prepare_fps1418 import ARM,OLD,RTL,BASE,TREE,OUT
import consumer_galaga1310 as cpu
import json

def start(job):
    mode,i=job
    fw,rom=(ARM,RTL) if mode=='sync' else (BASE,OLD)
    folder=OUT/'startup'/f'{mode}-{i}'
    def inject(s):
        return s+"""
cb(w,0x7000,0x7000,function(a,v) event("stage",v) end)
cb(w,0x2107,0x2107,function(a,v) event("mapbase",v) end)
"""
    with patch.object(cpu,'Trial',Trial):
        records=cpu.run(fw,'debug',old_stream('closed')[:2],layout(fw,'debug'),folder,
                    sink=rom/TREE/'sink-program.hex',board=164,instrument=inject,skew=i*640)
    events=[r.split() for r in (folder/'events').read_text().splitlines()]
    ready=next(q for q in events if q[0]=='stage' and q[3]=='3')
    ack=records[0]['final']
    show,=[q for q in events if q[0]=='mapbase' and int(ready[1])<int(q[1])<ack]
    return dict(skew=i*640,ready=int(ready[2]),display=int(show[2]),ack_line=records[0]['line'],
                ready_to_ack_ms=round((ack-int(ready[1]))/21477.27,4))
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        data={k:list(pool.map(start,[(k,i) for i in range(16)])) for k in ('sync','old')}
    (OUT/'startup.json').write_text(json.dumps(data,indent=2))
    for k,v in data.items():print(k,[q['ready_to_ack_ms'] for q in v])
