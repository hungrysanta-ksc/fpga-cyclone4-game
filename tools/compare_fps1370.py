# SPDX-License-Identifier: MIT
"""No-input KURO7 repeats. Count long holds between completed displays."""
from decode_cart1155 import ack_cycles
from report_fps1368 import report,Path,json,struct
from statistics import mean
from itertools import accumulate
import sys

def measure(folder,edition,suffixes=('',' (1)',' (2)')):
    rows=[]
    for suffix in suffixes:
        r=report(folder,edition,suffix)
        d=r['detail']
        n=d['frames']
        data=(folder/f'nes-frame-debug{edition}{suffix}.bin').read_bytes()
        gaps=ack_cycles(data,n,edition)
        if 1372<=edition<=1412 and n==len(gaps):assert abs(sum(gaps)/84000-d['last_ack_ms'])<11
        ticks=list(accumulate(gaps))
        windows=[(20,25),(47,51)]
        if edition==1368:
            assert len(ticks)==n and abs(ticks[-1]/84000-d['last_ack_ms'])<11
            a,b=[sum(start*84000000<=t<end*84000000 for t in ticks) for start,end in windows]
            long=sum(x>=42000000 for x in gaps[1:])
        else:
            a,b,long=d['ack20'],d['ack47'],d['over500']
            assert 0<=a+b<=n and 0<=long<n
            if len(gaps)==n:
                # 1370 uses 10 ms ticks. A count may differ at either edge.
                for (s,e),c in zip(windows,(a,b)):
                    assert sum(s+.02<t/84e6<e-.02 for t in ticks)<=c<=sum(s-.02<t/84e6<e+.02 for t in ticks)
        # A first-display peak can hide a smaller gap only in bin 0. If the
        # prefix cannot bound that bin, do not claim an exact maximum.
        peak=max([v['gap_ms'] for v in d['peaks'] if not v['first']]+[r['cadence']['max_ms']])
        if 1372<=edition<=1412 and not d['truncated']:
            # Prefer full-resolution maxima only when bin 0 has a non-startup
            # peak, or its other entries cannot exceed the known maximum.
            known=max(v['gap_ms'] for v in d['peaks'] if not v['first'])
            if not d['peaks'][0]['first'] or d['peaks'][0]['gap_ms']<=known:
                assert abs(peak-known)<=0.0245
                peak=known
        assert not d['truncated'] or ticks[-1]>6*84000000 or peak>=r['cadence']['first_ms']
        rows.append(dict(frames=n,fps=n/60,ack20=a,ack47=b,long500=long,max_ms=peak,e8=d['transfers']['E8']['calls']))
    return dict(runs=rows,average={k:round(mean(row[k] for row in rows),5) for k in rows[0]})

def compare(old,new,edition=1370):
    assert 1370<=edition<=1412
    baseline=edition-1 if edition>=1371 else 1368
    return {f'hardware{baseline}':old,f'hardware{edition}':new,
            'delta':{k:round(v-old['average'][k],5) for k,v in new['average'].items()}}
if __name__=='__main__':
    ed=1380 if '--1380' in sys.argv else 1379 if '--1379' in sys.argv else 1378 if '--1378' in sys.argv else 1377 if '--1377' in sys.argv else 1376 if '--1376' in sys.argv else 1375 if '--1375' in sys.argv else 1374 if '--1374' in sys.argv else 1373 if '--1373' in sys.argv else 1372 if '--1372' in sys.argv else 1371 if '--1371' in sys.argv else 1370
    base=f'hardware{ed-1}' if ed>=1371 else 'hardware1368'
    old=json.loads((Path(__file__).resolve().parents[1]/f'analysis/nes-fps{ed}.json').read_bytes())[base]
    runs=int(sys.argv[sys.argv.index('--runs')+1]) if '--runs' in sys.argv else 3
    assert runs>=1
    suffixes=('',)+tuple(f' ({i})' for i in range(1,runs))
    print(json.dumps(compare(old,measure(Path(sys.argv[1]),ed,suffixes),ed),indent=2))
