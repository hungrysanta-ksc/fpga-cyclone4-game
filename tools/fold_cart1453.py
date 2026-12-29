# SPDX-License-Identifier: MIT
"""Force a folded split to move through the physical Y wrap in both directions."""
import json
from prepare_cart1453 import ARM,OUT,MODES
from hit1453 import load,start_faults


def run():
    (data,pattern,pix),_=load(918)
    assert set(data[7])=={data[5][0]}
    line,=[y for y,w in enumerate(data[4]) if w>>49&1]
    assert line==131
    frames=[]
    # Change only the ring placement hint. Each source map already
    # lists its visible cells; the NES pixel oracle must stay identical.
    for delta in (0,0,-1,-2,-3,-4,-5,-5,-4,-3,-2,-1,0,1,2,3,4,5,6,7,8):
        parts=list(data)
        parts[4]=[v if v>>49&1 else (v&~0x3e0) | (((((v>>5)&31)+delta)%30)<<5) for v in data[4]]
        frames.append((parts,pattern,pix))
    # Pin an actual non-background pixel, retaining a real raw row
    # immediately after the folded case on both alternating banks.
    patch=list(data)
    patch[7]=data[7][:]
    patch[7][57]^=1
    raw=bytearray(pix)
    raw[256*line+57]=patch[7][57]
    frames.extend([(patch,pattern,bytes(raw))]*2)
    frames+=frames[-4:-2]
    results={}
    for mode in MODES:
        d=start_faults(ARM,mode,frames)
        r=d['report']
        results[mode]=dict(sha=r['pixels_sha256'],frames=r['frames'],
                           y=[e['phases'][0][3] % 256 for e in d['events']])
    assert results['debug']==results['release']
    assert len(set(results['debug']['y']))>=10
    (OUT/'folded-wrap.json').write_text(json.dumps(results,indent=2))
    print('PASS',results['debug'])


if __name__=='__main__':run()
