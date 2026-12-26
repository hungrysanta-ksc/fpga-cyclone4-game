# SPDX-License-Identifier: MIT
"""Reconcile the 1374 final ACKs and first-block observations with 1373."""
from itertools import accumulate
from statistics import mean
import json
import sys
from pathlib import Path

from decode_cart1155 import ack_cycles
from hardware_fps1371 import ROOT, compare, measure, summarize


def analyze(folder):
    old=json.loads((ROOT/'analysis/nes-hardware1373.json').read_bytes())
    baseline=old['hardware1373']
    assert baseline==json.loads((ROOT/'analysis/nes-fps1374.json').read_bytes())['hardware1373']
    data=compare(baseline,measure(folder,1374),1374)
    data['scope']=('Three runs per edition. First wait excluded. ACK timestamps quantized to 2048 cycles. '
        'Use hardware counters for 20-25 and 47-51. Five-second maxima need not have identical content. '
        'FPGA release and previous display ACK are distinct origins. SPI times overlap software phases.')
    cur=data['1374']=summarize(folder,1374)
    for r in cur['runs']:
        buf=(folder/('nes-frame-debug1374'+r['suffix']+'.bin')).read_bytes()
        cycles=ack_cycles(buf,r['session_frames'],1374)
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
    for ed,d in [('1373',old['1373']),('1374',cur)]:
        rows=d['runs']
        for key in rows[0]['intervals']:
            data['windows'].setdefault(key,{})[ed]=[r['intervals'][key]['fps'] for r in rows]
        for i in range(12):
            row=d['load'][str(5*i) if ed=='1373' else 5*i]
            data['peaks'].setdefault(str(5*i),{})[ed]=row['peak']
            row['ms_per_display']={field:round(mean(r['bins'][i][field]/r['bins'][i]['frames']
                                                    for r in rows),5)
                                   for field in ('receive_ms','plan_ms','seal_ms')}
        data.setdefault('per_display',{})[ed]={
            str(5*i):d['load'][str(5*i) if ed=='1373' else 5*i]['ms_per_display'] for i in range(12)}
    return data


if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['hardware1374'],result['fps_gain_percent'],result['1374']['cadence'])
    (ROOT/'analysis/nes-hardware1374.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
