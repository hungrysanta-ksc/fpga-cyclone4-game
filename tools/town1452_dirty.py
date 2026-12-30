# SPDX-License-Identifier: MIT
"""Test a write to one high CHR page with a different same-mask live alias."""
from unittest.mock import patch
from hashlib import sha256
import json,sys
import town1452_arm as arm

def run(tag='column'):
    (data,pattern,pixels),wire=arm.load('ref')
    tags={x&16383 for x in data[0]}
    hi,lo=2791,743
    assert {hi,lo}<=tags and hi//64!=lo//64 and hi//64%8==lo//64%8
    changed=bytearray(pattern)
    for j in range(8):changed[hi*16+j]^=255
    sequence=[0,0,0,1,1,1,0,0]
    frames=[(data,bytes(changed) if i else pattern,None if i else pixels) for i in sequence]
    clean=[0 if i==0 else 255^(1<<((hi//64)&7)) if sequence[i-1]!=v else 255 for i,v in enumerate(sequence)]
    old=arm.rebind
    def bind(packets,g,mask):
        return old(packets,g,clean[g-1] if mask else 0)
    proof=dict(tags=[hi,lo],folded_page=hi//64%8,clean=clean)
    baseline=None
    seen=[]
    picture=arm.cpu.picture
    def observe(*args):
        pixels=picture(*args)
        seen.append(sha256(pixels).hexdigest())
        return pixels
    with patch.object(arm,'rebind',bind),patch.object(arm.cpu,'picture',observe):
        for mode in ['release','debug']:
            for name,build,flag in [('all',arm.JBR.parent/'beta',False),('page',arm.OUT.parent/tag,True)]:
                seen.clear()
                r=arm.bench(build,mode,frames,[wire]*len(frames),flag,flag)
                assert len(seen)==len(sequence) and seen[0]!=seen[3]
                assert all(s==seen[3 if i else 0] for s,i in zip(seen,sequence,strict=True))
                if not baseline:baseline=r['pixels_sha256']
                assert r['pixels_sha256']==baseline
                proof[mode+'-'+name]=dict(sha=baseline,tiles=[x['tiles'] for x in r['traffic']])
                print(mode,name,proof[mode+'-'+name],flush=True)
    (arm.OUT/(tag+'-dirty.json')).write_text(json.dumps(proof,indent=2)+'\n')
if __name__=='__main__':run(*sys.argv[1:])
