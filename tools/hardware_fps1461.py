# SPDX-License-Identifier: MIT
"""Cross-check Cocoron 60s runs by endpoint, generation and grouped stop record."""
from pathlib import Path
from itertools import accumulate
from struct import unpack_from
import json,re
from report_fps1461 import ms_run
from decode_cart1155 import ack_cycles

def run(folder,suffix):
    def raw(kind,ext='bin'):
        return (folder/f'nes-{kind}-debug1461{suffix}.{ext}').read_bytes()
    status=dict(re.findall(r'(\w+)=([^\s]+)',raw('game-last','txt').decode()))
    assert all(status[k]==v for k,v in dict(id='8f',crc='c913299c',err='0',start='1',
        stop='1',base='1',video='0',rt='1',plan='0').items())
    stop=re.findall(rb'stage=DISPLAY_STOPPED (\d+)/(\d+)',raw('progress','txt'))[-1]
    assert tuple(map(int,stop))==unpack_from('<III',raw('stop'))[::2]
    data=raw('frame')
    assert unpack_from('<I',data,4)==(1461,)
    d=ms_run(data)
    assert d['runtime']['result']==1 and d['runtime']['receiver_error']==int(status['rx'])
    n=d['frames']
    assert n==int(status['frames']) and d['generation']==int(status['gen'])
    assert not d['truncated'] and not d['failed']
    gaps=[v/84000 for v in ack_cycles(data,n,1430)]
    ends=list(accumulate(gaps))
    assert abs(ends[-1]-d['last_ack_ms'])<10 and 59900<=ends[-1]<=60010
    bins=[sum(i<=t<i+5000 for t in ends) for i in range(0,60000,5000)]
    assert sum(bins)==n
    long_gaps=[dict(frame=i+1,end_s=round(ends[i]/1000,4),ms=round(gaps[i],3)) for i in range(1,n) if gaps[i]>60]
    return dict(acks=n,fps=round(n/60,4),generation=d['generation'],last_ack_ms=d['last_ack_ms'],
        by_5s=bins,after25=sum(bins[5:]),fps25_60=round(sum(bins[5:])/35,4),
        first_ms=round(gaps[0],3),over45=sum(x>45 for x in gaps[1:]),over60=len(long_gaps),
        max_ms=round(max(gaps[1:]),3),over60_details=long_gaps,d0=d['transfers']['D0'],
        endpoint={k:int(status[k]) for k in ('rt','rx','sink','win','long')},
        phase_ms={k:round(v['total_ms']/n,4) for k,v in d['phases'].items()},
        peaks=[{k:v for k,v in p.items() if v is not None and k!='tile_probe'} for p in d['peaks']])

if __name__=='__main__':
    output=Path(__file__).resolve().parents[1]/'analysis/nes-hardware1461.json'
    old=json.loads((output.parent/'nes-fps1461.json').read_bytes())['baseline']['console']
    runs=[run(Path.home()/'Downloads',s) for s in ('',' (1)',' (2)')]
    total=sum(r['acks'] for r in runs)
    report=dict(edition=1461,crc=old['crc'],seconds_per_run=60,baseline_1459=old['fps'],
        avg_fps=round(total/180,4),percent_gain=round(100*(total/(3*old['acks'])-1),3),
        avg25_60=round(sum(r['after25'] for r in runs)/105,4),runs=runs)
    output.write_bytes((json.dumps(report,indent=2)+'\n').encode())
    for r in runs:
        print(r['by_5s'],r['endpoint'],r['over60_details'])
    print(report['avg_fps'],report['percent_gain'],report['avg25_60'])
