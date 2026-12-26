# SPDX-License-Identifier: MIT
"""Analyze complete KURO7 hardware sets, using ACK end times for both editions."""
from decode_cart1155 import ack_cycles
from compare_fps1370 import measure, compare, report, accumulate, mean, json, struct, Path, sys
ROOT=Path(__file__).resolve().parents[1]

def details(folder,edition,suffixes=('',' (1)',' (2)')):
    runs=[]
    for suffix in suffixes:
        r=report(folder,edition,suffix)
        d=r.pop('detail')
        assert d['partial'] and not d['truncated']
        if not 1371<=edition<=1412:assert d['runtime']['receiver_error']==21
        data=(folder/f'nes-frame-debug{edition}{suffix}.bin').read_bytes()
        gaps=ack_cycles(data,d['frames'],edition)
        stamps=list(accumulate(gaps))
        assert abs(stamps[-1]/84000-d['last_ack_ms'])<11 and stamps[-1]<60*84000000
        r.update(suffix=suffix,partial=d['partial'],runtime=d['runtime'],last_ack_ms=d['last_ack_ms'],
                 phases=d['phases'],transfers=d['transfers'],holds={},intervals={},peaks=d['peaks'])
        for ms in (100,200,300,500):
            hits=[g for g in gaps[1:] if g>=ms*84000]
            r['holds'][str(ms)]=dict(count=len(hits),total_ms=round(sum(hits)/84000,4))
        for start,end in [(i,i+5) for i in range(0,60,5)]+[(47,51)]:
            indexes=[i for i,t in enumerate(stamps) if start*84000000<=t<end*84000000]
            count=len(indexes)
            r['intervals'][f'{start}-{end}']=dict(acks=count,fps=count/(end-start),
                worst_ms=round(max(gaps[i] for i in indexes if i)/84000,4))
        if edition==1370:
            assert d['ack20']==r['intervals']['20-25']['acks']
            assert d['ack47']==r['intervals']['47-51']['acks']
        for p in d['peaks']:
            p['end_s']=round(stamps[p['frame']-1]/84000000,6)
        r['worst']=max((p for p in d['peaks'] if not p['first']),key=lambda p:p['gap_ms'])
        assert abs(r['worst']['gap_ms']-r['cadence']['max_ms'])<=(0.0245 if 1372<=edition<=1412 else 0)
        if 1372<=edition<=1412 and (not d['peaks'][0]['first'] or d['peaks'][0]['gap_ms']<=r['worst']['gap_ms']):
            r['cadence']['max_ms']=r['worst']['gap_ms']
        runs.append(r)
    def avg(fn):return round(mean(fn(r) for r in runs),5)
    stats={k:avg(lambda r:r['worst'][k]) for k in ('to_commit_ms','commit_to_seal_ms','seal_to_ack_ms',
                                                    'seal_entry_to_wire_done_ms','wire_done_to_ack_ms')}
    return dict(runs=runs,mean_worst_ms=stats,windows={k:avg(lambda r:r['windows'][k]['fps']) for k in runs[0]['windows']},
        transfer_ms={k:avg(lambda r:r['transfers'][k]['total_ms']) for k in ('E8','E0','D0')},
        holds={k:avg(lambda r:r['holds'][k]['count']) for k in runs[0]['holds']})

if __name__=='__main__':
    folder=Path(sys.argv[1])
    data=compare(measure(folder,1368),measure(folder,1370))
    assert data['hardware1368']==json.loads((ROOT/'analysis/nes-fps1370.json').read_bytes())['hardware1368']
    data['scope']='Three full 60 s runs per edition. End-of-ACK windows. Exclude startup from holds. Peaks are per-run maxima, not matched generations. Transfer times overlap phases.'
    for ed in (1368,1370):
        d=details(folder,ed)
        data[str(ed)]=d
        print(ed,{k:v for k,v in d.items() if k!='runs'})
    (ROOT/'analysis/nes-hardware1370.json').write_bytes((json.dumps(data,indent=2)+'\n').encode())
