# SPDX-License-Identifier: MIT
"""Decode the 1453 JBK game ID and the complete last RUN, without modifying source files."""
from pathlib import Path
from itertools import accumulate
from statistics import mean
from collections import Counter
from hashlib import sha256
import re,json,struct
from decode_cart1155 import decode,ack_cycles
from prepare_cart1454 import OUT


def measure():
    src=Path.home()/'Downloads'
    files={k:(src/f'nes-{k}-debug1453.{e}').read_bytes()
           for k,e in [('frame','bin'),('progress','txt'),('stop','bin'),('game-last','txt')]}
    assert {'id=c8','crc=5106b981','start=1','stop=1','base=1','rt=1','err=0','video=0',
            'rx=0','menu=PREPARED_RESET_HELD'}<=set(files['game-last'].decode().split())
    # Sectors wrap in place. Use the logical sequence, not the last physical line.
    stops=re.findall(rb'seq=(\d+) stage=DISPLAY_STOPPED (\d+)/(\d+)',files['progress'])
    seq,*last=max(stops,key=lambda x:int(x[0]))
    assert tuple(map(int,last))==struct.unpack_from('<III',files['stop'])[::2]
    assert b'stage=MENU_PREPARED 65536/65536' in files['progress']
    data=bytearray(files['frame'])
    assert struct.unpack_from('<II',data)==(0x3531425a,1453) and len(data)==7616
    # The same grouped 1430 ABI. Change only the decoder's in-memory copy.
    struct.pack_into('<I',data,4,1430)
    d=decode(data,board=0xc8)
    frames=d['frames']
    rt=d['runtime']
    assert not d['failed'] and not d['truncated'] and rt['result']==1
    assert rt['sent']==rt['retired'] and d['transfers']['EA']['calls']==frames
    assert d['partial'] and d['generation']==frames+1
    gaps=[x/84000 for x in ack_cycles(data,frames,1430)]
    ends=[t/1000 for t in accumulate(gaps)]
    assert len(ends)==frames and abs(ends[-1]*1000-d['last_ack_ms'])<10 and 59.9<=ends[-1]<=60
    probes=d['peaks']
    assert all(abs(gaps[x['frame']-1]-x['gap_ms'])<.05 for x in probes)
    hist=Counter(round(g/16.64) for g in gaps[1:])
    bins=[]
    for start in range(0,60,5):
        here=[g for g,t in zip(gaps,ends) if start<=t<start+5]
        bins.append(dict(start=start,acks=len(here),fps=len(here)/5,max_ms=round(max(here),3),
                         over60=sum(g>60 for g in here)))
    windows={k:round(mean(x[k] for x in probes),3) for k in
             ('gap_ms','first_d1_relative_ms','data_ms','to_commit_ms','commit_to_seal_ms','seal_to_ack_ms')}
    return dict(files={k:sha256(v).hexdigest() for k,v in files.items()},duration_s=60,stop_seq=int(seq),
       frames=frames,fps=round(frames/60,4),last_ack_ms=d['last_ack_ms'],runtime=rt,
       note='Deadline while opening the next output. Guard error 2 after result 1. No release crash trace.',
       partial=d['partial'],vblank_approx_excluding_start=hist,over60=sum(g>60 for g in gaps[1:]),
       bins_by_ack=bins,phases=d['phases'],transfers=d['transfers'],
       peaks=[[round(ends[i],4),round(gaps[i],3)] for i in sorted(range(1,frames),key=lambda i:-gaps[i])[:8]],
       detail_frames=[x['frame'] for x in probes],detail_means_ms=windows)


if __name__=='__main__':
    d=measure()
    (OUT/'hardware.json').write_text(json.dumps(d,indent=2)+'\n')
    print(d['frames'],d['fps'],d['detail_means_ms'])
