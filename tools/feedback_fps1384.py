# SPDX-License-Identifier: MIT
"""Replay the tested queue timings separately from the initial free-running ARM comparison."""
from late_fps1384 import *
import return_fps1382 as service

standard=service.input_data
def inputs(end):
    if end not in pin.groups:return standard(end)
    slots=flow.schedule(OUT/'pins/wide1','u'+str(end))[1]
    d=json.loads((OUT/f'wire{end}/d1.json').read_bytes())
    with patch.dict(flow.wire,d), patch.object(flow,'parts',pin.parts), \
         patch.object(flow.ref,'pattern',lambda k:pin.saved(k)[784:4880]):
        seq,_,delays=flow.frames(end,sequence=pin.groups[end])
    return seq,slots,delays

def rerun(a):
    trial,mode,end,ready=a
    fw=BASE if trial=='map15' else OUT/trial
    results=OUT/trial if end in pin.groups else fw
    with patch.object(flow.Track,"extra_empty_steps",1024,create=True),patch.object(service,'OUT',OUT),patch.object(service,'input_data',inputs):
        for display in [False,True]:
            service.feedback(*a,display=display,fw=fw,results=results)
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(rerun,product(sys.argv[1].split(','),['debug','release'],map(int,sys.argv[2:]),[7000,14000,32000,34000])))
