# SPDX-License-Identifier: MIT
"""Compare three submitted KURO7 runs against two recorded 1372 runs."""
from hardware_fps1371 import ROOT,Path,compare,measure,summarize,json,sys,mean
from decode_cart1155 import ack_cycles
from itertools import accumulate

def analyze(folder):
    suffixes=('', ' (1)', ' (2)')
    old=json.loads((ROOT/'analysis/nes-hardware1372.json').read_bytes())
    baseline=old['hardware1372']
    assert baseline==json.loads((ROOT/'analysis/nes-fps1373.json').read_bytes())['hardware1372']
    data=compare(baseline,measure(folder,1373,suffixes),1373)
    data['scope']=('Two 1372 sessions vs three 1373 sessions. Completed displays only. '
        'Use firmware counters for 20-25 and 47-51. Five-second rows use integrated ACK end times. '
        'First wait excluded from holds. 1373 endpoints quantized to 2048 cycles, peaks exact. '
        'SPI time overlaps waits. Five-second maxima need not describe identical content.')
    cur=data['1373']=summarize(folder,1373,suffixes)
    for r in cur['runs']:
        raw=(folder/('nes-frame-debug1373'+r['suffix']+'.bin')).read_bytes()
        cycles=ack_cycles(raw,r['session_frames'],1373)
        gaps=cycles[1:]
        r['long_gaps']=[dict(frame=i,end_s=round(t/84e6,6),ms=round(g/84000,4))
                        for i,(g,t) in enumerate(zip(cycles,accumulate(cycles)),1)
                        if i>1 and g>=8400000]
        assert len(gaps)==r['session_frames']-1 and r['runtime']['result']==1
        assert r['worst']['gap_ms']==r['cadence']['max_ms']
        r['holds']['100']['count_bounds']=[sum(x>=8400000+offset for x in gaps) for offset in (2047,-2047)]
        assert len(r['long_gaps'])==r['holds']['100']['count']
    data['fps_gain_percent']=round(100*data['delta']['frames']/baseline['average']['frames'],4)
    data['windows']={}
    for key in cur['runs'][0]['intervals']:
        data['windows'][key]={}
        for ed,d in [('1372',old['1372']),('1373',cur)]:
            data['windows'][key][ed]=[r['intervals'][key]['fps'] for r in d['runs']]
    data['peaks']={}
    for i in (10,20,45,50):
        data['peaks'][str(i)]={'1372':old['1372']['load'][str(i)]['peak'],'1373':cur['load'][i]['peak']}
    return data

if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['hardware1373'],result['fps_gain_percent'],result['1373']['cadence'])
    print(result['peaks'])
    (ROOT/'analysis/nes-hardware1373.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
