# SPDX-License-Identifier: MIT
"""KURO7 fixed-duration hardware comparison. Keep timeout and boundary evidence."""
from hardware_fps1370 import details, ROOT, report, compare, measure, mean, json, Path, sys

def summarize(folder,ed,suffixes=('',' (1)',' (2)')):
    data=details(folder,ed,suffixes)
    runs=data['runs']
    for r in runs:
        d=report(folder,ed,r['suffix'])['detail']
        assert d['transfers']['EA']['calls']==sum(b['frames'] for b in d['bins'])==d['frames']
        for b in d['bins']:
            # nes_budget210_plan records 32 B for kind 1 (OBJ), 16 B otherwise.
            b['obj_plans']=b['tile_bytes']//16-b['plans']
            assert b['tile_bytes']%16==0 and 0<=b['obj_plans']<=b['plans']
        r['bins']=d['bins']
        r['waits']=d['waits']
        r['ack_windows']={}
        for key,start,end in [('ack20',20,25),('ack47',47,51)]:
            v=r['intervals'][f'{start}-{end}']
            # Compare firmware tick counters against integrated sub-ms gaps.
            r['ack_windows'][key]=dict(counter=d[key],integrated=v['acks'],fps=d[key]/(end-start))
            assert abs(v['acks']-d[key])<=1
    def avg(f):return round(mean(f(r) for r in runs),5)
    data['cadence']={k:avg(lambda r:r['cadence'][k]) for k in ('first_ms','median_ms','p95_ms','max_ms','over70')}
    data['service']={}
    for op in ['D0','D1','E0','E1','E8','E9']:
        data['service'][op]=dict(calls=avg(lambda r:r['transfers'][op]['calls']),
            total_ms=avg(lambda r:r['transfers'][op]['total_ms']),
            ms_per_display=avg(lambda r:r['transfers'][op]['total_ms']/r['session_frames']))
    data['load']={}
    for i in range(12):
        row=data['load'][5*i]={}
        for field in ('tile_bytes','plans','hits','obj','obj_plans','e8_bytes','e0_bytes','d0_calls','frames'):
            row[field]=avg(lambda r:r['bins'][i][field]/(r['bins'][i]['frames'] if field!='frames' else 5))
        row['obj_plans_all_runs']=sum(r['bins'][i]['obj_plans'] for r in runs)
        if 1385<=ed<=1412:continue  # dedicated peaks, no 5s maxima
        row['peak']=dict((field,avg(lambda r:r['peaks'][i][field])) for field in
            ('end_s','gap_ms','first_d1_relative_ms','data_ms','to_commit_ms','commit_to_seal_ms',
             'seal_entry_to_wire_done_ms','wire_done_to_ack_ms'))
    return data

if __name__=='__main__':
    folder=Path(sys.argv[1])
    data=compare(measure(folder,1370),measure(folder,1371),1371)
    assert data['hardware1370']==json.loads((ROOT/'analysis/nes-fps1371.json').read_bytes())['hardware1370']
    data['scope']=('Three runs per build. Firmware 10ms ACK counters for segment FPS. Integrated ACK end times for intervals and holds. '
        'Exclude initial wait from holds. Load is five-second start bins per displayed frame, frames column in FPS. '
        'Peak is the mean of bin maxima, not identical game states. SPI overlaps processing and waits.')
    for ed in (1370,1371):
        d=data[str(ed)]=summarize(folder,ed)
        print(ed,d['windows'],d['cadence'],d['holds'],d['service'])
        for i in (10,20,45,50):print(i,d['load'][i])
        print([(r['intervals']['47-51']['worst_ms'],r['holds']['200']['count']) for r in d['runs']])
    (ROOT/'analysis/nes-hardware1371.json').write_bytes((json.dumps(data,indent=2)+'\n').encode())
