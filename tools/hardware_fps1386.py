# SPDX-License-Identifier: MIT
from hardware_fps1380 import ROOT, Path, analyze, sys, json

from decode_cart1155 import decode, ack_cycles
from itertools import accumulate
from hashlib import sha256
from statistics import mean

def windows(folder,edition):
    results=[]
    for suffix in ('',' (1)',' (2)'):
        data=(folder/f'nes-frame-debug{edition}{suffix}.bin').read_bytes()
        assert int.from_bytes(data[4:8],'little')==edition
        run=decode(data,board=0xa0)
        g=ack_cycles(data,run['frames'],edition)
        assert not run['truncated'] and not run['failed']
        ts=list(accumulate(g))
        assert len(g)==run['frames'] and min(g)>0 and 59<ts[-1]/84e6<=60
        q={'partial_at_stop':run['partial'],'suffix':suffix,'sha256':sha256(data).hexdigest(),'frames':len(g)}
        for center in [46.29,47.86]:
            ids=[j for j,z in enumerate(ts) if abs(z/84e6-center)<=.1]
            i=max(ids,key=g.__getitem__)
            q[str(center)]=dict(frame=i+1,end=ts[i]/84e6,previous_ms=g[i-1]/84000,peak_ms=g[i]/84000,
                next_ms=g[i+1]/84000,prev_pair_ms=sum(g[i-1:i+1])/84000,
                max_pair_ms=max(g[j-1]+g[j] for j in ids)/84000,
                max_three_ms=max(sum(g[j-1:j+2]) for j in ids)/84000,
                probe=next((p for p in run['peaks'] if p['frame']==i+1),None))
            if edition in (1385,1386):
                slot=8 if center==46.29 else 9
                detail,=[p for p in run['peaks'] if p['slot']==slot]
                end_s=ts[detail['frame']-1]/84e6
                assert detail['start_s']-.011<=end_s<detail['window_end_s']+.011
                q[str(center)]['window_peak']=dict(detail,ack_end_s=end_s,
                    skipped_to_date=detail['generation']-detail['frame'])
        results.append(q)
    return results

def comparison(report,folder):
    # ACK ends define display windows. Transfer load uses firmware frame-start bins.
    rows={}
    for ed in (1382,1385,1386):
        data=(report if ed==1386 else json.loads((ROOT/f'analysis/nes-hardware{ed}.json').read_bytes()))
        b=data[str(ed)]
        runs=b['runs']
        if ed!=1386 and not all((folder/f"nes-frame-debug{ed}{r['suffix']}.bin").is_file() for r in runs):
            # A clean log directory may contain only the new captures.
            prior=json.loads((ROOT/'analysis/nes-hardware1385.json').read_bytes())['matched']
            rows[ed]=prior[str(ed)]
            continue
        probes=windows(folder,ed)
        row=rows[ed]=dict(frames=sum(r['session_frames'] for r in runs),
            generation_gaps=[r['generation']-r['session_frames'] for r in runs],
            over70=sum(r['cadence']['over70'] for r in runs),
            at_least100=sum(r['holds']['100']['count'] for r in runs))
        for key in ('46.29','47.86'):
            row[key]={k:mean(r[key][k] for r in probes) for k in ('peak_ms','max_pair_ms','max_three_ms')}
        for start,end in ((20,25),(45,50),(47.75,49.1),(0,60)):
            intervals=[]
            for r,p in zip(runs,probes,strict=True):
                assert r['suffix']==p['suffix'] and r['raw_sha256']['frame']==p['sha256']
                buf=(folder/f"nes-frame-debug{ed}{r['suffix']}.bin").read_bytes()
                g=ack_cycles(buf,r['session_frames'],ed)
                intervals.extend(t/84000 for j,(t,at) in enumerate(zip(g,accumulate(g)))
                                 if j and start<=at/84e6<end)
            row[f'{start}-{end}']=dict(intervals=len(intervals),
                over70=sum(ms>70 for ms in intervals),over70_total_ms=sum(ms for ms in intervals if ms>70))
        assert row['0-60']['over70']==row['over70']
    return rows

def workloads(report):
    # Count completed displays by ACK time, work by the firmware's bin.
    out={}
    for ed in (1382,1385,1386):
        src=report if ed==1386 else json.loads((ROOT/f'analysis/nes-hardware{ed}.json').read_bytes())
        runs=src[str(ed)]['runs']
        row=out[ed]={}
        for start,end in ((0,60),(20,25),(30,35),(35,40),(30,40),(45,50),(55,60)):
            bins=[b for run in runs for b in run['bins'] if start<=b['start_s']<end]
            assert len(bins)==3*(end-start)//5
            completed=sum(run['intervals'][f'{t}-{t+5}']['acks'] for run in runs for t in range(start,end,5))
            n=sum(b['frames'] for b in bins)
            work={k:sum(b[k] for b in bins) for k in ('receive_ms','plan_ms','seal_ms','d0_calls','ingress_bytes','tile_bytes','e8_bytes','e0_bytes')}
            assert not work['e8_bytes']%20 and not work['e0_bytes']%20
            row[f'{start}-{end}']=dict(acks=completed,fps=completed/(3*(end-start)),work_frames=n,
                e8=work['e8_bytes']//20,e0=work['e0_bytes']//20,totals=work,
                per_work_frame={k:v/n for k,v in work.items()})
        full=row['0-60']
        assert full['acks']==report['matched'][ed]['frames']==full['work_frames']
        assert all(full[key.lower()]==sum(x['transfers'][key]['calls'] for x in runs) for key in ('E0','E8'))
    return out

if __name__=='__main__':
    report=analyze(Path(sys.argv[1]),1386)
    report['focus']=windows(Path(sys.argv[1]),1386)
    report['matched']=comparison(report,Path(sys.argv[1]))
    report['workloads']=workloads(report)
    print(report['delta'])
    (ROOT/'analysis/nes-hardware1386.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
