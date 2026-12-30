# SPDX-License-Identifier: MIT
"""LAG console comparison, 1446 and 1447. Only the last RUN after slot restore."""
from collections import Counter
from itertools import accumulate
from pathlib import Path
import json
import re
import struct

from metrics_lag1447 import OUT as PRIOR, ack_cycles, decode, recording

OUT=PRIOR.parent/'nes-window1448'


def capture(edition):
    dl=Path.home()/'Downloads'
    game,=[p for p in dl.glob(f'nes-game-last-debug{edition}*.txt')
           if 'id=c7 crc=a1e48d00' in p.read_text()]
    status=game.read_text().split()
    assert {'err=0','rt=1','rx=0','video=0','stop=1','base=1'}<=set(status)
    def read(kind,ext):
        return game.with_name(game.stem.replace('game-last',kind)+'.'+ext).read_bytes()
    progress=read('progress','txt')
    last=re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)',progress)[-1]
    assert tuple(map(int,last))==struct.unpack_from('<III',read('stop','bin'))[::2]
    data=bytearray(read('frame','bin'))
    assert struct.unpack_from('<II',data)==(0x3531425a,edition)
    # The same grouped trace layout as 1430. Only modify the local decoder input.
    struct.pack_into('<I',data,4,1430)
    d=decode(data,board=0xc7)
    a=d['runtime']
    n=d['frames']
    assert {f'frames={n}',f"gen={d['generation']}"}<=set(status)
    assert a['sent']==a['retired'] and not d['failed'] and not d['truncated']
    assert not any(a[k] for k in ('video_error','window_error','plan_error','sink_error'))
    cycles=ack_cycles(data,n,1430)
    gaps=[x/84000 for x in cycles]
    t=[x/84000 for x in accumulate(cycles)]
    assert len(gaps)==n and abs(t[-1]-d['last_ack_ms'])<10
    # These are ACK intervals rounded to 16.64 ms, not measured SNES VBlank counts.
    fields=[round(g/16.64) for g in gaps]
    long=[i for i in range(1,n) if gaps[i]>60]
    groups=[i for i in long if fields[i:i+3]==[4,3,1]]
    display=sum(b['display_e0'] for b in d['bins'])
    queue=sum(b['queue_e0'] for b in d['bins'])
    assert display+queue==d['transfers']['E0']['calls']
    avg={k:round(v['total_ms']/n,4) for k,v in {**d['phases'],**d['transfers']}.items()}
    avg.update({k:round(sum(b[k] for b in d['bins'])/n,3)
                for k in ('map_dirty','tile_bytes','d0_calls','queue_e0','display_e0')})
    avg['d1_blocks']=round(d['transfers']['D1']['calls']/n,3)
    windows=[]
    for start in range(0,int(t[-1]),5000):
        end=min(start+5000,t[-1])
        ids=[i for i,x in enumerate(t) if start<x<=end]
        windows.append(dict(start_s=start//1000,end_s=round(end/1000,5),acks=len(ids),
                            fps=round(len(ids)*1000/(end-start),3),above60=sum(i in long for i in ids)))
    peaks=[]
    for p in d['peaks']:
        i=p['frame']-1
        assert abs(p['gap_ms']-gaps[i])<=.025
        peaks.append(dict(frame=p['frame'],time_s=round(t[i]/1000,4),gap_ms=p['gap_ms'],
                          first_d1_ms=p['first_d1_relative_ms'],data_ms=p['data_ms'],
                          commit_to_seal_ms=p['commit_to_seal_ms'],seal_send_ms=p['seal_entry_to_wire_done_ms'],
                          seal_sent_to_ack_ms=p['wire_done_to_ack_ms'],tile=p['tile_probe']))
    return dict(edition=edition,ack_count=n,start_to_final_ms=round(t[-1],4),fps=round(n*1000/t[-1],3),
                first_ms=round(gaps[0],4),longest_after_first_ms=round(max(gaps[1:]),4),
                over_60ms=len(long),over_60_pct=round(100*len(long)/(n-1),3),
                approx_fields=dict(sorted(Counter(fields[1:]).items())),
                approx_fields_vs_two=sum(fields[1:])-2*(n-1),groups_431=len(groups),
                group_431_starts_s=[round(t[i]/1000,4) for i in groups],
                first_to_last_windows=windows,per_ack=avg,observations=peaks)


def main():
    baseline=recording()
    old,new=map(capture,(1446,1447))
    for key in ('ack_count','start_to_final_ms','fps'):
        assert old[key]==baseline[key]
    assert len(new['observations'])==12
    report=dict(scope='Different manual routes. Durations stop at the last final ACK. Exclude startup from gaps. '
                      'VBlank counts are rounded ACK intervals. Phase and protocol costs overlap. '
                      'The grouped probe covers 16 s onwards and has no 4-3-1 example.',
                prior=old,current=new,fps_change_pct=round(100*(new['fps']/old['fps']-1),2))
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'lag-metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',old['fps'],new['fps'],new['per_ack'])
    print(new['first_to_last_windows'])


if __name__=='__main__':main()
