# SPDX-License-Identifier: MIT
"""Reconcile the 1376 final ACKs and first-block observations with 1375."""
from itertools import accumulate
from statistics import mean
from hashlib import sha256
import json
import sys
from pathlib import Path

from decode_cart1155 import ack_cycles
from hardware_fps1371 import ROOT, compare, measure, summarize


def analyze(folder):
    old=json.loads((ROOT/'analysis/nes-hardware1375.json').read_bytes())
    baseline=old['hardware1375']
    assert baseline==json.loads((ROOT/'analysis/nes-fps1376.json').read_bytes())['hardware1375']
    data=compare(baseline,measure(folder,1376),1376)
    data['scope']=('Three runs per edition. First wait excluded. ACK timestamps quantized to 2048 cycles. '
        'Use hardware counters for 20-25 and 47-51. Five-second maxima need not have identical content. '
        'FPGA release and previous display ACK are distinct origins. SPI times overlap software phases.')
    cur=data['1376']=summarize(folder,1376)
    for r in cur['runs']:
        buf=(folder/('nes-frame-debug1376'+r['suffix']+'.bin')).read_bytes()
        cycles=ack_cycles(buf,r['session_frames'],1376)
        assert len(cycles)==r['session_frames'] and r['runtime']['result']==1
        r['long_gaps']=[dict(frame=i,end_s=round(t/84e6,6),ms=round(g/84000,4))
                        for i,(g,t) in enumerate(zip(cycles,accumulate(cycles)),1)
                        if i>1 and g>=8400000]
        r['holds']['100']['count_bounds']=[sum(x>=8400000+offset for x in cycles[1:])
                                          for offset in (2047,-2047)]
        assert len(r['long_gaps'])==r['holds']['100']['count']
        for q in r['peaks']:
            probe=q['input_probe']
            if probe['last_empty_start_relative_ms'] is not None:
                # The hardware samples status between the first and last SPI bytes.
                probe['offer_to_d1_upper_ms']=round(q['first_d1_relative_ms']-
                                                     probe['last_empty_start_relative_ms'],4)
                assert probe['offer_to_d1_upper_ms']>=probe['ready_response_to_d1_ms']
    data['fps_gain_percent']=round(100*data['delta']['frames']/baseline['average']['frames'],4)
    data['windows']={}
    data['peaks']={}
    for ed,d in [('1375',old['1375']),('1376',cur)]:
        rows=d['runs']
        for key in rows[0]['intervals']:
            data['windows'].setdefault(key,{})[ed]=[r['intervals'][key]['fps'] for r in rows]
        for i in range(12):
            row=d['load'][str(5*i) if ed=='1375' else 5*i]
            data['peaks'].setdefault(str(5*i),{})[ed]=row['peak']
            row['ms_per_display']={field:round(mean(r['bins'][i][field]/r['bins'][i]['frames']
                                                    for r in rows),5)
                                   for field in ('receive_ms','plan_ms','seal_ms')}
        data.setdefault('per_display',{})[ed]={
            str(5*i):d['load'][str(5*i) if ed=='1375' else 5*i]['ms_per_display'] for i in range(12)}
    # The shot is bracketed by the 30-35 and 35-40 s buckets.
    # Count complete ACKs only, not a partial SEAL at 60 s.
    data['scene_windows']={}
    for name,keys in [('30-40',['30-35','35-40']),('45-50',['45-50'])]:
        for ed,src in [('1375',old['1375']),('1376',cur)]:
            counts=[sum(run['intervals'][k]['acks'] for k in keys) for run in src['runs']]
            data['scene_windows'].setdefault(name,{})[ed]=dict(
                displays=counts,mean_fps=round(mean(counts)/(5*len(keys)),5))
    # Both releases used the same 2048-cycle quantization. Group by
    # completion, not by the start of a gap spanning a bin boundary.
    data['diagnostics']={}
    for ed,src in [(1375,old['1375']),(1376,cur)]:
        diag=data['diagnostics'][str(ed)]=[]
        for run in src['runs']:
            row=dict(generation_minus_displays=run['generation']-run['session_frames'],
                     peak_offsets=[q['generation']-q['frame'] for q in run['peaks']])
            diag.append(row)
            path=folder/f"nes-frame-debug{ed}{run['suffix']}.bin"
            if ed==1375 and not path.exists():
                continue
            buf=path.read_bytes()
            if sha256(buf).hexdigest()!=run['raw_sha256']['frame']:
                if ed==1375:
                    continue
                raise ValueError('frame file changed during analysis')
            gaps=ack_cycles(buf,run['session_frames'],ed)
            times=list(accumulate(gaps))
            assert len(times)==run['session_frames']
            row['over70_by_end_bin']=[sum(g>5880000 and k*84000000<=t<(k+5)*84000000
                for g,t in zip(gaps[1:],times[1:])) for k in range(0,60,5)]
            row['late_bounds']=[sum(g>5880000+delta and 45*84000000<=t<50*84000000
                for g,t in zip(gaps[1:],times[1:])) for delta in (2047,-2047)]
    return data


if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['hardware1376'],result['fps_gain_percent'],result['1376']['cadence'])
    (ROOT/'analysis/nes-hardware1376.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
