# SPDX-License-Identifier: MIT
"""Compare the two submitted KURO7 runs against three recorded 1371 runs."""
from hardware_fps1371 import ROOT,Path,compare,measure,summarize,json,sys,mean
from decode_cart1155 import ack_cycles

def analyze(folder):
    suffixes=('', ' (1)')
    old=json.loads((ROOT/'analysis/nes-hardware1371.json').read_bytes())
    baseline=old['hardware1371']
    assert baseline==json.loads((ROOT/'analysis/nes-fps1372.json').read_bytes())['hardware1371']
    data=compare(baseline,measure(folder,1372,suffixes),1372)
    data['scope']=('Three 1371 sessions vs two 1372 sessions. Completed displays only. '
        'Use firmware counters for 20-25 and 47-51. Five-second rows use integrated ACK end times. '
        'First wait excluded from holds. 1372 endpoints quantized to 2048 cycles, peaks exact. '
        'SPI time overlaps waits. Five-second maxima need not describe identical content.')
    cur=data['1372']=summarize(folder,1372,suffixes)
    for r in cur['runs']:
        raw=(folder/('nes-frame-debug1372'+r['suffix']+'.bin')).read_bytes()
        gaps=ack_cycles(raw,r['session_frames'],1372)[1:]
        assert len(gaps)==r['session_frames']-1 and r['runtime']['result']==1
        assert r['worst']['gap_ms']==r['cadence']['max_ms']
        r['holds']['100']['count_bounds']=[sum(x>=8400000+offset for x in gaps) for offset in (2047,-2047)]
    data['fps_gain_percent']=round(100*data['delta']['frames']/baseline['average']['frames'],4)
    data['windows']={}
    for key in cur['runs'][0]['intervals']:
        data['windows'][key]={}
        for ed,d in [('1371',old['1371']),('1372',cur)]:
            data['windows'][key][ed]=[r['intervals'][key]['fps'] for r in d['runs']]
    data['peaks']={}
    for i in (10,20,45,50):
        data['peaks'][str(i)]={'1371':old['1371']['load'][str(i)]['peak'],'1372':cur['load'][i]['peak']}
    return data

if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['hardware1372'],result['fps_gain_percent'],result['1372']['cadence'])
    print(result['peaks'])
    (ROOT/'analysis/nes-hardware1372.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
