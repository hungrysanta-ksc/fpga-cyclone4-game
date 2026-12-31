# SPDX-License-Identifier: MIT
"""Read 1469's last RUN relative ACKs and compare the Mesen motion reference."""
from decode_cart1155 import decode
from play_fps1470 import OUT
from PIL import Image
from itertools import accumulate
from hashlib import sha256
from pathlib import Path
from statistics import median
import json,struct,sys


def measure(log):
    raw=bytearray(log.read_bytes())
    assert len(raw)==7616 and struct.unpack_from('<I',raw,4)==(1469,)
    # 1430 understands the common ACK trace and time bins. Do not interpret
    # later extended peak fields as 1430 data or modify the user's log.
    struct.pack_into('<I',raw,4,1430)
    x=decode(raw,board=162)
    gaps=x['ack_gaps_ms']
    assert len(gaps)==x['frames'] and not x['failed'] and not x['truncated']
    early=[d for t,d in zip(accumulate(gaps),gaps) if t<20000]
    result={}
    for n,samples in [(20,early),(60,gaps)]:
        result[str(n)]=dict(ack=len(samples),fps=len(samples)/n,median_ms=round(median(samples),4),
                            worst_ms=max(samples),over60=sum(d>60 for d in samples))
    result.update(transfers={k:x['transfers'][k] for k in ('E8','E9','E0')},
                  starts_per_5s=[row['frames'] for row in x['bins']],last_ack_ms=x['last_ack_ms'])
    frames=[]
    for i in range(202,1403):
        with Image.open(OUT/'idle'/f'tmnt{i}.png') as im:
            assert im.size==(256,240)
            frames.append(sha256(im.convert('RGB').crop((0,8,256,232)).tobytes()).digest())
    result['reference']=dict(pairs=len(frames)-1,changed=sum(a!=b for a,b in zip(frames,frames[1:])),unique=len(set(frames)))
    return result


if __name__=='__main__':
    baseline=measure(Path(sys.argv[1]))
    print(baseline)
    (OUT/'baseline.json').write_text(json.dumps(baseline,indent=2))
