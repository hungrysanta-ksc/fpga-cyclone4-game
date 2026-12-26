# SPDX-License-Identifier: MIT
"""Replay three generations with measured D1 production and the final generation's grant schedule."""
from arm_fps1383 import OUT,BASE,sys
import test_fps1383 as pin, flow_fps1380 as flow
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from itertools import product
import json

def job(a):
    name,mode,end,ready=a
    path=BASE if name=='map15' else OUT/name
    frames=flow.frames
    slots=flow.schedule(OUT/'pins/wide1','u'+str(end))
    d=json.loads((OUT/f'wire{end}/d1.json').read_bytes())
    # The 45.1 ms empty-input window exceeds the old eight idle RUN steps.
    # Charge every firmware poll. Do not change the firmware or the peer deadline.
    with patch.object(flow.Track,'extra_empty_steps',1024 if ready>16000 else 0,create=True), \
         patch.dict(flow.wire,d), patch.object(flow,'parts',pin.parts), \
         patch.object(flow.ref,'pattern',lambda k:pin.saved(k)[784:4880]), \
         patch.object(flow,'schedule',lambda *_:slots), \
         patch.object(flow,'frames',lambda *_:frames(end,sequence=pin.groups[end])):
        # Keep reference replay results out of older probe directories.
        out=OUT/name/'timed'/f'{mode}-{end}-16000-{ready}'
        if (out/'result.json').exists() and (out/'result.json').stat().st_mtime >= (path/mode/'link/src/obj-nes-100/firmware.stm').stat().st_mtime:return
        flow.main(path,mode,end,16000,ready,0,results=OUT/name)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for end in map(int,sys.argv[2:]):
            ready=(0,8000,10000,14000,61100) if end==849 else (0,8000,10000,14000)
            list(pool.map(job,product(sys.argv[1].split(','),('debug','release'),[end],ready)))
