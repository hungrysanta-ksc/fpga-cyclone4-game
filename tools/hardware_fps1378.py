# SPDX-License-Identifier: MIT
"""Compare three physical KURO7 runs per edition. Keep ACK timing and frame-start bins separate."""
from hashlib import sha256
from itertools import accumulate
from statistics import mean
import sys
import json
from pathlib import Path
from decode_cart1155 import ack_cycles
from hardware_fps1371 import ROOT, measure, summarize, compare

def collect(folder, edition, detail):
    bins = {str(i): [] for i in range(0,60,5)}
    for run in detail['runs']:
        frame = (folder/f"nes-frame-debug{edition}{run['suffix']}.bin").read_bytes()
        assert sha256(frame).hexdigest() == run['raw_sha256']['frame']
        gaps = ack_cycles(frame,run['session_frames'],edition)
        times = list(accumulate(gaps))
        assert len(gaps) == run['session_frames'] and min(gaps)>0
        assert abs(times[-1]/84000-run['last_ack_ms']) < 11 and times[-1]<5040000000
        run['last_completed_s'] = round(times[-1]/84e6,6)
        run['long_gaps'] = [dict(frame=i,end_s=round(t/84e6,6),ms=round(g/84000,4))
                             for i,(g,t) in enumerate(zip(gaps,times),1) if i>1 and g>=8400000]
        assert len(run['long_gaps']) == run['holds']['100']['count']
        run['holds']['100']['count_bounds'] = [sum(g>=8400000+offset for g in gaps[1:])
                                              for offset in (2047,-2047)]
        run['transition_14s'] = [dict(end_s=round(t/84e6,6),gap_ms=round(g/84000,5))
                                 for t,g in zip(times,gaps) if 13.9*84e6<t<14.1*84e6 and g>5880000]
        for k,rows in bins.items():
            q = [g for g,t in zip(gaps[1:],times[1:]) if t//420000000==int(k)//5]
            assert len(q)+int(k=='0') == run['intervals'][f'{k}-{int(k)+5}']['acks']
            vb = [round(g/(84000*16.639)) for g in q]
            rows.append(dict(approx_intervals=[sum(n==j for n in vb) for j in range(1,5)]
                             + [sum(n>=5 for n in vb)],over70=sum(g>5880000 for g in q),
                             mid=sum(3500000<g<=5880000 for g in q),
                             excess_ms=round(sum(max(0,g-2800000) for g in q)/84000,4)))
    for k,rows in bins.items():
        group = detail['load'][int(k) if int(k) in detail['load'] else k]
        group['by_ack_end'] = rows
        group['per_display_by_frame_start'] = {
            field:round(mean(r['bins'][int(k)//5][field]/r['bins'][int(k)//5]['frames']
                             for r in detail['runs']),5)
            for field in ('receive_ms','plan_ms','seal_ms','e1_bytes','e0_bytes','d0_calls',
                          'map_dirty','obj','bg','tile_bytes','obj_plans')}
        group['ack_fps'] = round(mean(r['intervals'][f'{k}-{int(k)+5}']['fps'] for r in detail['runs']),5)

def analyze(folder):
    old = json.loads((ROOT/'analysis/nes-hardware1377.json').read_bytes())
    baseline = old['hardware1377']
    assert baseline == json.loads((ROOT/'analysis/nes-fps1378.json').read_bytes())['hardware1377']
    data = compare(baseline,measure(folder,1378),1378)
    data['scope'] = ('Uninterrupted 60 s. First wait excluded from gap buckets. Approximate VBlank buckets '
                     '1,2,3,4,5+ use nearest 16.639 ms from ARM ACKs, not PPU observations. '
                     'Budget bins follow frame start and include partial work. Peaks need not be matched scenes.')
    data['fps_gain_percent'] = round(100*data['delta']['frames']/baseline['average']['frames'],4)
    data['1377'] = old['1377']
    data['1378'] = summarize(folder,1378)
    for ed in (1377,1378):
        collect(folder,ed,data[str(ed)])
    return data

if __name__=='__main__':
    result=analyze(Path(sys.argv[1]))
    print(result['hardware1378'],result['fps_gain_percent'])
    (ROOT/'analysis/nes-hardware1378.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
