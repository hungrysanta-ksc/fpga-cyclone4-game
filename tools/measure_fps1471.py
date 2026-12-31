# SPDX-License-Identifier: MIT
"""Compare last RUN display ACK intervals and separate traffic from wall time."""
from board_fps1471 import OUT
from pathlib import Path
from decode_cart1155 import decode
from itertools import accumulate
from statistics import median
import struct,json,re,sys


def read(f):
    data=bytearray(f.read_bytes())
    name=f.name.replace('nes-frame','nes-game-last').replace('.bin','.txt')
    header=(f.parent/name).read_text()
    chip,crc,count=re.search(r'id=(\w+) crc=(\w+) .*?frames=(\d+)',header).groups()
    edition=struct.unpack_from('<I',data,4)[0]
    assert (chip,crc,edition) in [('8e','680b27f3',1469),('a2','1f590c8c',1470)]
    assert len(data)==7616 and 'start=1 err=0' in header and 'stop=1' in header
    assert (f.parent/name.replace('game-last','progress')).stat().st_size
    assert (f.parent/name.replace('game-last','stop').replace('.txt','.bin')).stat().st_size
    # The common trace layout is unchanged. Leave title-specific peak fields unused.
    struct.pack_into('<I',data,4,1430)
    x=decode(data,board=int(chip,16))
    gaps=x['ack_gaps_ms']
    assert x['frames']==len(gaps)==int(count) and not x['truncated'] and not x['failed']
    assert abs(sum(gaps)-x['last_ack_ms'])<15 and x['last_ack_ms']>59500
    result=dict(board=chip,crc=crc,edition=edition,generation=x['generation'])
    for sec in (20,60):
        g=[v for t,v in zip(accumulate(gaps),gaps) if t<sec*1000]
        result[str(sec)]=dict(ack=len(g),fps=round(len(g)/sec,3),over60=sum(v>60 for v in g),
                            median_ms=round(median(g),3),worst_ms=max(g))
    result['worst_at_s']=round(sum(gaps[:gaps.index(max(gaps))+1])/1000,3)
    result['bins']=[{k:b[k] for k in ('start_s','frames','map_dirty','tile_bytes','e1_bytes','e8_bytes','receive_ms','plan_ms','seal_ms')} for b in x['bins']]
    result['traffic']={k:x['transfers'][k] for k in ('E8','E9','E1')}
    return result


if __name__=='__main__':
    first,second,boat,fire=map(Path,sys.argv[1:])
    logs={k:read(f) for k,f in zip(['slot1_run1','slot1_run2','slot2','fire'],[first,second,boat,fire])}
    for k,x in logs.items():
        assert x['board']==('8e' if k=='fire' else 'a2')
        print(k,x['20'],x['60'],x['worst_at_s'])
    (OUT/'measured.json').write_text(json.dumps(logs,indent=2))
