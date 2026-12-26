# SPDX-License-Identifier: MIT
"""Hardware ACK timeline, bus totals and independently sampled receiver peaks."""
from hardware_fps1380 import ROOT,Path,analyze,sys,json
from decode_cart1155 import ack_cycles
from itertools import accumulate
from hashlib import sha256

def late_five(ts,g,probes):
    """Anchor at the nearest completed ACK, then follow exactly five intervals."""
    anchor=min(range(len(ts)),key=lambda i:abs(ts[i]-55270*84000))
    assert anchor+5<len(ts)
    frames=[]
    for i in range(anchor+1,anchor+6):
        entry=dict(frame=i+1,ack_s=round(ts[i]/84000000,6),gap_ms=round(g[i]/84000,4))
        p=probes.get(i+1)
        if p:
            assert abs(p['end_s']-ts[i]/84000000)<.0001
            entry['measured']={k:p.get(k) for k in ('first_d1_relative_ms','to_commit_ms',
                'commit_to_seal_ms','seal_entry_to_wire_done_ms','wire_done_to_ack_ms')}
        frames.append(entry)
    return dict(anchor_s=round(ts[anchor]/84000000,6),frames=frames,
                span_ms=round((ts[anchor+5]-ts[anchor])/84000,4))

def summary(folder,ed,runs):
    bins={}
    for i,j,key in ((4,5,20),(5,6,25),(6,7,30),(7,8,35),(6,8,'30-40'),(9,10,45),(10,11,50),(11,12,55),(0,12,'all')):
        b=[v for r in runs for v in r['bins'][i:j]]
        n=sum(v['frames'] for v in b)
        fields=('receive_ms','plan_ms','seal_ms','d0_calls','ingress_bytes','tile_bytes','e8_bytes','e0_bytes','e1_bytes')
        bins[key]={k:round(sum(v[k] for v in b)/n,4) for k in fields}
        assert all(v['e0_bytes']%20==0 for v in b)
        bins[key]['e0_calls']=round(sum(v['e0_bytes'] for v in b)/(20*n),4)
        if ed>=1396:
            for field in ('queue_e0','display_e0'):
                bins[key][field]=round(sum(v[field] for v in b)/n,4)
            assert sum(v['queue_e0']+v['display_e0'] for v in b)*20==sum(v['e0_bytes'] for v in b)
    agg={}
    for op in ('D0','D1','D2','D3'):
        a=[r['transfers'][op] for r in runs]
        agg[op]={k:sum(v[k] for v in a) for k in ('calls','bytes','total_ms')}
    for r in runs:
        # A debug deadline may interrupt a read before its D2.
        diff=r['transfers']['D1']['calls']-r['transfers']['D2']['calls']
        assert 0<=diff<=int(r['partial'])
    rows=[]
    for r in runs:
        data=(folder/f"nes-frame-debug{ed}{r['suffix']}.bin").read_bytes()
        assert sha256(data).hexdigest()==r['raw_sha256']['frame']
        g=ack_cycles(data,r['session_frames'],ed)
        ts=list(accumulate(g))
        assert len(g)==r['session_frames'] and 59<ts[-1]/84e6<=60 and min(g)>0
        row=dict(sha256=r['raw_sha256']['frame'],frames=len(g),generation_gap=r['generation']-len(g))
        # Keep adjacent ACKs so splitting a gap is not mistaken for faster gameplay.
        # Gaps are assigned by final ACK, not by the start of the hold.
        # Bucket completed displays by the ACK clock, independently of
        # the five-second operation counters (which use frame start).
        if ed>=1404:
            starts=[x for x in r['peaks'] if x.get('startup')]
            assert len(starts)==1 and starts[0]['frame']==1
            start=starts[0]
            done=sum(start[k] for k in ('to_commit_ms','commit_to_seal_ms','seal_entry_to_wire_done_ms'))
            assert abs(done+start['wire_done_to_ack_ms']-start['gap_ms'])<0.001
            assert abs(start['gap_ms']-g[0]/84000)<0.0245
            row['first_display']=dict(wire_ms=round(done,4),wire_to_e0_ms=start['wire_done_to_ack_ms'],
                                      observed_ack_ms=start['gap_ms'])
        row['acks_per_second']=[0]*60
        for stamp in ts:
            row['acks_per_second'][min(59,stamp//84000000)]+=1
        assert sum(row['acks_per_second'])==r['session_frames']
        # The slowest sampled frame in a bin can move between runs.
        # Use the ACK clock for the same time windows and bind a stage
        # breakdown only if the probe belongs to that precise frame.
        row['event_windows']={}
        probes={p['frame']:p for p in r['peaks']}
        row['late_five']=late_five(ts,g,probes)
        for start,end in ((23.232,23.256),(33.35,33.37),(51,52),(55.29,55.47)):
            events=[]
            for i,stamp in enumerate(ts):
                if not start*84000000<=stamp<end*84000000:
                    continue
                probe=probes.get(i+1)
                if probe is not None:
                    assert abs(probe['end_s']-stamp/84000000)<.0001
                    assert abs(probe['gap_ms']-g[i]/84000)<.025
                events.append(dict(frame=i+1,ack_s=round(stamp/84000000,6),
                                   gap_ms=round(g[i]/84000,4),
                                   probe_slot=probe['slot'] if probe else None))
            row['event_windows'][f'{start}-{end}']=events
        # Characterize the pacing of the ACK stream separately from throughput.
        # A single brief interval may adjoin two long ones. Count each long one once.
        if ed>=1399:
            medium=[i for i in range(1,len(g)) if 45*84000<g[i]<58*84000]
            row['pacing']=dict(under22=sum(dt<22*84000 for dt in g[1:]),
                between45and58=len(medium),
                adjacent_under22=sum((i>1 and g[i-1]<22*84000) or
                    (i+1<len(g) and g[i+1]<22*84000) for i in medium))
            indices=[i for i,v in enumerate(ts) if 30*84000000<=v<40*84000000]
            row['pacing_30_40']=dict(under22=sum(g[i]<22*84000 for i in indices),
                over45_adjacent_under22=sum(g[i]>45*84000 and min(g[i-1],g[i+1])<22*84000
                                            for i in indices))
        indices=[i for i,v in enumerate(ts) if 30<=v/84e6<40]
        row['pace_detail']={
            'over45':sum(g[i]>45*84000 for i in indices),
            'near_two':sum(25*84000<=g[i]<=42*84000 for i in indices),
            'long_then_short':sum(g[i]>45*84000 and g[i+1]<22*84000 for i in indices),
            'long_then_short_within_four':sum(g[i]>45*84000 and min(g[i+1:i+5])<22*84000 for i in indices)}
        row[f'transitions{ed}']={}
        for target in (13.94,26.13,30.21,38.37,50.48,55.43):
            ids=[i for i,v in enumerate(ts) if abs(v/84e6-target)<=0.14]
            assert ids
            longest=max(ids,key=lambda i:g[i])
            row[f'transitions{ed}'][str(target)]=dict(
                count=len(ids),peak_ms=g[longest]/84000,
                peak_end_s=ts[longest]/84e6,pair_ms=(g[longest]+g[longest+1])/84000,
                ack_s=[round(ts[i]/84e6,6) for i in ids])
            entry=row[f'transitions{ed}'][str(target)]
            entry.update(next_gap_ms=g[longest+1]/84000,peak_frame=longest+1)
            follow=next((p for p in r['peaks'] if p['frame']==longest+2),None)
            if ed>=1398 and follow and follow.get('successor_of_slot') is not None:
                if any(p['slot']==follow['successor_of_slot'] and p['frame']==longest+1 for p in r['peaks']):
                    assert abs(follow['end_s']-ts[longest+1]/84e6)<.0001
                    assert abs(follow['gap_ms']-entry['next_gap_ms'])<0.025
                    stages=('to_commit_ms','commit_to_seal_ms','seal_entry_to_wire_done_ms','wire_done_to_ack_ms')
                    assert abs(sum(follow[k] for k in stages)-follow['gap_ms'])<0.001
                    entry['next_probe']=follow
            # A shorter hold may come from a later previous ACK. Only
            # join a probe if it belongs to this exact displayed frame.
            peak=next((p for p in r['peaks'] if p['frame']==longest+1),None)
            if peak is not None and longest>0:
                start=ts[longest-1]/84e6
                assert abs(peak['end_s']-ts[longest]/84e6)<.0001
                row[f'transitions{ed}'][str(target)].update(
                    previous_ack_s=start,first_d1_s=start+peak['first_d1_relative_ms']/1000,
                    commit_s=start+peak['to_commit_ms']/1000)
        row['ack_s_30_to_30p18']=[v/84e6 for v in ts if 30*84000000<=v<3018*840000]
        row['long_pairs']=[dict(end_s=ts[i]/84e6,gap_ms=g[i]/84000,next_ms=g[i+1]/84000,
                                pair_ms=(g[i]+g[i+1])/84000)
                           for i in range(1,len(g)-1) if g[i]>70*84000]
        for a,b in [(0,60),(20,25),(23,25),(25,30),(30,35),(35,40),(30,40),(45,50),(50,55),(50,56),(55,56),(55.04,56.32),(55,60)]:
            ids=[i for i,t in enumerate(ts) if a<=t/84e6<b]
            # Include the first ACK in FPS, exclude startup from holds.
            ms=[g[i]/84000 for i in ids if i]
            row[f'{a}-{b}']=dict(fps=round(len(ids)/(b-a),4),max_ms=max(ms),acks=len(ids),
                over45=sum(t>45 for t in ms),over80=sum(t>80 for t in ms),excess70_ms=sum(max(0,t-70) for t in ms),
                over70=[[i+1,ts[i]/84e6,g[i]/84000] for i in ids if i and g[i]>5880000])
        assert len(row['0-60']['over70'])==r['cadence']['over70']
        if ed>=1386:
            row['peaks']=[p for p in r['peaks'] if p['slot'] in ((3,8,9) if ed>=1387 else (3,5))]
            assert len(row['peaks'])==(3 if ed>=1387 else 2)
            if ed>=1398:
                byslot={p['slot']:p for p in r['peaks']}
                row['confirmed_successors']={k:byslot[k+5] for k in (1,2)
                    if k in byslot and k+5 in byslot and byslot[k+5]['frame']==byslot[k]['frame']+1}
            row['neighbors']={}
            for p in row['peaks']:
                assert abs(ts[p['frame']-1]/84e6-p['end_s'])<.0001
                i=p['frame']-1
                if 0<i<len(g)-1:
                    row['neighbors'][p['slot']]=dict(previous_s=ts[i-1]/84e6,end_s=ts[i]/84e6,
                        next_gap_ms=g[i+1]/84000,pair_ms=(g[i]+g[i+1])/84000)
        rows.append(row)
    return dict(transfer_totals=agg,per_display_start_bins=bins,ack_runs=rows)

def targets(focus, edition):
    """Compare intervals by final ACK and keep all repeated runs."""
    from statistics import mean
    rows=focus['ack_runs']
    window=focus['per_display_start_bins']['30-40']
    return dict(runs=len(rows),fps=mean(r['frames'] for r in rows)/60,
                reached30=sum(r['frames']>=1800 for r in rows),
                frames50_56=mean(sum(r['acks_per_second'][50:56]) for r in rows),
                frames55_56=mean(r['acks_per_second'][55] for r in rows),
                over45_30_40=mean(r['30-40']['over45'] for r in rows),
                receive_ms=window['receive_ms'],d0=window['d0_calls'],
                peak55_ms=mean(r[f'transitions{edition}']['55.43']['peak_ms'] for r in rows)
                          if edition>=1402 else None)


def initial_ack_groups(report):
    """Exploratory grouping only. No firmware threshold or inference of hardware phase."""
    from statistics import mean
    points=[]
    for ed in range(1398,1407):
        stored=report if ed==1406 else json.loads((ROOT/f'analysis/nes-hardware{ed}.json').read_bytes())
        by_hash={r['raw_sha256']['frame']:r for r in stored[str(ed)]['runs']}
        for row in report['focus'][ed]['ack_runs']:
            r=by_hash[row['sha256']]
            assert row['frames']==r['session_frames']
            start=next((p for p in r['peaks'] if p['frame']==1),None)
            points.append(dict(edition=ed,suffix=r['suffix'],first_ms=r['cadence']['first_ms'],
                first_wire_done_to_ack_ms=start['wire_done_to_ack_ms'] if start else None,
                frames=row['frames'],over45=row['0-60']['over45'],over45_30_40=row['30-40']['over45'],
                frames50_56=sum(row['acks_per_second'][50:56]),max55_56_ms=row['55-56']['max_ms']))
    result={}
    for label,subset in [('earlier_editions',[r for r in points if r['edition']<1406]),
                         ('1406',[r for r in points if r['edition']==1406])]:
        result[label]={}
        for tag,short in [('under72',True),('at_least72',False)]:
            data=[r for r in subset if (r['first_ms']<72)==short]
            if data:
                result[label][tag]=dict(n=len(data),first_range_ms=[min(r['first_ms'] for r in data),
                    max(r['first_ms'] for r in data)],**{k:mean(r[k] for r in data) for k in
                    ('frames','over45','over45_30_40','frames50_56','max55_56_ms')})
    return dict(description='Post hoc split inside a gap in first ACK times. Build and phase are confounded.',
                observations=points,groups=result)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    import re
    # Include every numbered session. A partial set must fail validation.
    names=set()
    for p in folder.glob('nes-*-debug1406*'):
        m=re.fullmatch(r'nes-(?:frame|stop|progress|game-last)-debug1406( \([1-9]\d*\))?\.(?:bin|txt)',p.name)
        if m:names.add(m[1] or '')
    suffixes=sorted(names,key=lambda s:int(s[2:-1]) if s else 0)
    assert suffixes, 'No 1406 logs found'
    report=analyze(folder,1406,suffixes)
    assert len({r['raw_sha256']['frame'] for r in report['1406']['runs']})==len(suffixes), 'Duplicate frame log'
    report['focus']={1395:json.loads((ROOT/'analysis/nes-hardware1395.json').read_bytes())['focus']['1395'],
                     1398:json.loads((ROOT/'analysis/nes-fps1406.json').read_bytes())['physical_baseline'],
                     1399:json.loads((ROOT/'analysis/nes-hardware1399.json').read_bytes())['focus']['1399'],
                     1400:json.loads((ROOT/'analysis/nes-hardware1400.json').read_bytes())['focus']['1400'],
                     1401:json.loads((ROOT/'analysis/nes-hardware1401.json').read_bytes())['focus']['1401'],
                     1402:json.loads((ROOT/'analysis/nes-hardware1402.json').read_bytes())['focus']['1402'],
                     1403:json.loads((ROOT/'analysis/nes-hardware1403.json').read_bytes())['focus']['1403'],
                     1404:json.loads((ROOT/'analysis/nes-hardware1404.json').read_bytes())['focus']['1404'],
                     1405:json.loads((ROOT/'analysis/nes-hardware1405.json').read_bytes())['focus']['1405'],
                     1406:summary(folder,1406,report['1406']['runs'])}
    report['target_acks_23_25']={ed:[sum(row['acks_per_second'][23:25]) for row in data['ack_runs']] for ed,data in report['focus'].items()}
    from statistics import mean
    report['vs1398']={}
    for ed in (1398,1399,1400,1401,1402,1403,1404,1405,1406):
        f=report['focus'][ed]
        rows=f['ack_runs']
        bins=f['per_display_start_bins']['30-40']
        # Keep the original peak-based metric. If the second gap is
        # longer, that metric pairs it with a third, unrelated display.
        # Also align both transitions by time across all builds.
        for row in rows:
            for key in ('13.94','26.13'):
                event=row[f'transitions{ed}'][key]
                times=event['ack_s']
                i=min(range(len(times)),key=lambda j:abs(times[j]-float(key)))
                if i==0 or i==len(times)-1 or abs(times[i]-float(key))>=0.04:
                    event['aligned_pair_ms']=None
                    continue
                event['aligned_pair_ms']=round((times[i+1]-times[i-1])*1000,3)
                event['aligned_end_s']=times[i]
        report['vs1398'][ed]=dict(fps=mean(x['frames'] for x in rows)/60,
            fps50_56=mean(sum(x['acks_per_second'][50:56]) for x in rows)/6,
            short30_40=[x.get('pacing_30_40',{}).get('under22') for x in rows],
            over45_30_40=mean(x['30-40']['over45'] for x in rows),
            d0=bins['d0_calls'],receive_ms=bins['receive_ms'],
            aligned_pair_ms={k:(mean(x[f'transitions{ed}'][k]['aligned_pair_ms'] for x in rows)
                                if all(x[f'transitions{ed}'][k]['aligned_pair_ms'] is not None for x in rows) else None)
                             for k in ('13.94','26.13')},
            pair_ms={k:mean(x[f'transitions{ed}'][k]['pair_ms'] for x in rows)
                     for k in ('13.94','26.13')})
    metrics=report['targets']={v:targets(report['focus'][v],v) for v in (1398,1402,1403,1404,1405,1406)}
    prior,baseline,now=(metrics[v] for v in (1398,1404,1406))
    report['observed']=dict(mean30=now['fps']>=30,steady30_40=now['over45_30_40']<=prior['over45_30_40'],
        maintain50_56=now['frames50_56']>=baseline['frames50_56'],
        shorter55=now['peak55_ms']<baseline['peak55_ms'])
    report['initial_ack']=initial_ack_groups(report)
    observation=report['observed']
    observation['five_span_ms']=[r['late_five']['span_ms'] for r in report['focus'][1406]['ack_runs']]
    observation['start_and_cadence_by_run']=[dict(**row['first_display'],
        over45=row['30-40']['over45'],under22=row['pacing_30_40']['under22'],
        matches_run_1_or_4=row['30-40']['over45']<=9 and row['pacing_30_40']['under22']<=1
                          and row['30-40']['acks']>=296) for row in report['focus'][1406]['ack_runs']]
    observation['every_run_stable']=all(x['matches_run_1_or_4'] for x in observation['start_and_cadence_by_run'])
    print(metrics,report['observed'])
    (ROOT/'analysis/nes-hardware1406.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
