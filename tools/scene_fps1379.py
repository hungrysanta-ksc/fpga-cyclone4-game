# SPDX-License-Identifier: MIT
"""Compare partially blank transition captures with the pre-write pattern bytes."""
from prepare_fps1379 import OUT,BASE
import capture_fps1373 as near,capture_fps1379 as far
import sample_fps1378 as probes
from verify_fps1379 import inspect
from sample_fps1378 import trial,ref,schedule,patch
from verify_fps1373 import make
from clock_fps1378 import packet_times
import json,sys

def pattern(key):
    return (near if int(key[1:])<1000 else far).state(key)[784:4880]

def verify(root):
    rows={}
    with patch.object(probes,'inspect',inspect),patch.object(ref,'SRC',OUT/'pin01/wide1'),patch.object(ref,'pattern',pattern),patch.object(ref,'part',lambda k:ref.fields(k,OUT=ref.SRC,edition=1117)):
        for key in ['u845','u3043']:
            schedule(ref.SRC,key)
            row=rows[key]={}
            for mode in ('debug','release'):
                row[mode]=trial(root,key,mode)
                print(key,mode,row[mode],flush=True)
            assert row['debug']==row['release']
            row['prior']=trial(BASE,key,'debug')
            assert row['debug']['screen']==row['prior']['screen']
    (root/'scene.json').write_text(json.dumps(rows,indent=2))
if __name__=='__main__':verify(OUT/sys.argv[1])
