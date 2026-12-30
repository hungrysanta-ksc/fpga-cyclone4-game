# SPDX-License-Identifier: MIT
"""Match the five 1459 console runs by file CRC and count completed displays."""
from pathlib import Path
from itertools import accumulate
from math import ceil
from struct import unpack_from,pack_into
import json,re,sys
from decode_cart1155 import decode,ack_cycles
from nes_library1458 import rom

def report(folder,suffix):
    def content(name,ext):
        return (folder/f'nes-{name}-debug1459{suffix}.{ext}').read_bytes()
    text=content('game-last','txt').decode()
    fields=dict(re.findall(r'(\w+)=([^\s]+)',text))
    assert {'start=1','stop=1','err=0','rom=0','rt=1','base=1','video=0','plan=0'}<=set(text.split())
    game=rom(int(fields['crc'],16)).name
    last=re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)',content('progress','txt'))[-1]
    assert tuple(map(int,last))==unpack_from('<III',content('stop','bin'))[::2]
    data=bytearray(content('frame','bin'))
    assert unpack_from('<II',data)==(0x3531425a,1459)
    pack_into('<I',data,4,1430)  # unchanged grouped ZB15 layout, in memory only
    d=decode(data,board=int(fields['id'],16))
    n=d['frames']
    assert int(fields['frames'])==n and d['failed']==0 and not d['truncated']
    gaps=[c/84000 for c in ack_cycles(data,n,1430)]
    times=list(accumulate(gaps))
    assert len(times)==n and abs(times[-1]-d['last_ack_ms'])<10 and 59900<=times[-1]<=60010
    intervals=gaps[1:]
    peak=max(intervals)
    bins=[sum(i<=t<i+5000 for t in times)/5 for i in range(0,60000,5000)]
    assert sum(round(f*5) for f in bins)==n
    r=dict(game=game,crc=fields['crc'],suffix=suffix.strip(),board=fields['id'],acks=n,fps=round(n/60,3),
           last_ack_ms=d['last_ack_ms'],generation=d['generation'],sink=int(fields["sink"]),receiver=int(fields['rx']),
           first_ms=round(gaps[0],2),p95_ms=round(sorted(intervals)[ceil(.95*len(intervals))-1],2),
           over45=sum(t>45 for t in intervals),over60=sum(t>60 for t in intervals),
           over100=sum(t>100 for t in intervals),max_ms=round(peak,2),
           max_end_s=round(times[gaps.index(peak,1)]/1000,3),fps_by_5s=bins,
           phase_ms={k:round(v['total_ms']/n,3) for k,v in d['phases'].items()},
           spi_ms={k:round(v['total_ms']/n,3) for k,v in d['transfers'].items()},
           d0_calls=d['transfers']['D0']['calls'],d1_calls=d['transfers']['D1']['calls'],
           long_gaps=[dict(end_s=round(t/1000,3),gap_ms=round(g,2))
                      for t,g in zip(times[1:],intervals) if g>100])
    return r

if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else Path.home()/'Downloads'
    runs=[report(folder,s) for s in ('',' (1)',' (2)',' (3)',' (4)')]
    assert {r['crc'] for r in runs}=={'f7c8f42d','872adc83','bf822264','c913299c','130e399b'}
    for r in runs:
        print(r['game'],r['fps'],r['p95_ms'],r['over45'],r['over60'],r['over100'],r['max_ms'],r['max_end_s'],r['fps_by_5s'],r['phase_ms'],r['spi_ms']['D0'])
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1460.json').write_bytes(
      (json.dumps(dict(edition=1459,seconds=60,exclude_initial_gap=True,runs=runs),indent=2)+'\n').encode())
