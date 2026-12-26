# SPDX-License-Identifier: MIT
from arm_fps1388 import OUT, BASE, sys
from verify_fps1380 import verify
from equal_fps1380 import capture, ref, patch, frames, capture_fps1380, OUT as RAW
import json

def compare(root):
    rows={}
    orig=ref.far.state
    with patch.object(ref.far,'state',lambda k:capture_fps1380.state(k) if (RAW/'capture'/(k+'.trace')).exists() else orig(k)):
        for end in (1470,-1470,2910,2970,-2970,3000):
            seq,flat,_=frames(abs(end),end<0)
            base=capture(BASE,'debug',flat)
            data=rows[end]={'base':base}
            for mode in ('debug','release'):
                after=capture(root,mode,seq)
                assert [x['digest'] for x in after]==[x['digest'] for x in base]
                data[root.name+mode]=after
            assert data[root.name+'debug']==data[root.name+'release']
            print(end,base[-1]['wire'],after[-1]['wire'],flush=True)
    (root/'equal.json').write_text(json.dumps(rows,indent=2))

if __name__=='__main__':
    root=OUT/sys.argv[1]
    for task in sys.argv[2:]:
        if task=='windows':
            import results_fps1384 as r
            with patch.object(r,'OUT',OUT):
                data=r.equality(root.name)
                assert 2779 in data and 2873 in data
                (root/'windows.json').write_text(json.dumps(data,indent=2))
        elif task=='equal':compare(root)
        elif task=='more':
            import scene_fps1379 as transition, sample_fps1378 as samples
            with patch.object(transition,'BASE',BASE),patch.object(samples,'BASE',BASE):
                transition.verify(root)
                samples.samples(root)
        else:
            assert task in ('checks','pixels','banks','cross','loan')
            verify(root,task,1388,BASE)
