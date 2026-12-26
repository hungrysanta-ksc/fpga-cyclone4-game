# SPDX-License-Identifier: MIT
"""Reconstruct each new pin sample independently before testing bank reuse."""
from prepare_fps1387 import OUT,BASE
from bus_fps1387 import cases,fields,state
from sample_fps1378 import ref,trial,schedule,patch,json,sys

def test(root,arm):
    path=root/'wide1'
    with patch.object(ref,'SRC',path),patch.object(ref,'part',lambda k:fields(k,OUT=path,edition=1117)),\
         patch.object(ref,'pattern',lambda k:state(k)[784:4880]):
        for seq in cases:
            for n in seq:
                key='u'+str(n)
                schedule(path,key)
                dst=arm/(key+'-visible.json')
                row=dict(before=trial(BASE,key,'debug'),debug=trial(arm,key,'debug'),release=trial(arm,key,'release'))
                print(key,row['debug']['reconstructed_mismatches'],row['debug']['rows'],row['before']['reconstructed_mismatches'],flush=True)
                assert row['debug']==row['release'] and row['debug']['screen']==row['before']['screen']
                dst.write_text(json.dumps(row,indent=2))
if __name__=='__main__':test(OUT/sys.argv[1],OUT/sys.argv[2])
