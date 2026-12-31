# SPDX-License-Identifier: MIT
"""Compare last RUN display ACK intervals and separate traffic from wall time."""
from rtl_fps1472 import OUT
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
    assert (chip,crc,edition) in [('8e','680b27f3',1471),('8e','7aabbb0c',1471),('8d','871fd397',1471),('a6','15f9a645',1471)]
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
        g=[v for t,v in zip(accumulate(gaps),gaps) if sec==60 or t<sec*1000]
        result[str(sec)]=dict(ack=len(g),fps=round(len(g)/sec,3),over60=sum(v>60 for v in g),
                            median_ms=round(median(g),3),worst_ms=max(g))
    result['worst_at_s']=round(sum(gaps[:gaps.index(max(gaps))+1])/1000,3)
    result['bins']=[{k:b[k] for k in ('start_s','frames','map_dirty','tile_bytes','e1_bytes','e8_bytes','e9_bytes','plans','display_e0','queue_e0','receive_ms','plan_ms','seal_ms')} for b in x['bins']]
    result['traffic']={k:x['transfers'][k] for k in ('E8','E9','E1')}
    return result


if __name__=='__main__':
    logs={}
    for k,suffix in zip(('fire','mcpads','akuma','batman'),('',' (1)',' - Akumajou Densetsu',' (1) - Batman (J)')):
        x=logs[k]=read(Path.home()/'Downloads'/('nes-frame-debug1471'+suffix+'.bin'))
        print(k,x['60'],x['worst_at_s'],x['traffic']['E8'])
        for b in x['bins']:
            print(b['start_s'],b['frames']/5,b['map_dirty'],b['e8_bytes'],b['e1_bytes'],int(b['receive_ms']),int(b['seal_ms']))
    (OUT/'measured.json').write_text(json.dumps(logs,indent=2))
