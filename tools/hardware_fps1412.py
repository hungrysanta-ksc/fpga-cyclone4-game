# SPDX-License-Identifier: MIT
"""Count all distinct timed KURO7 runs. Keep 1411 as the physical reference."""
from hardware_fps1379 import ROOT,Path,measure,capture,sys,json
from hardware_fps1406 import summary,targets
from statistics import mean
import re
from itertools import accumulate
from decode_cart1155 import ack_cycles

def middle(folder,edition,runs):
    results=[]
    for r in runs:
        data=(folder/f"nes-frame-debug{edition}{r['suffix']}.bin").read_bytes()
        gaps=ack_cycles(data,r['session_frames'],edition)
        ends=list(accumulate(gaps))
        ids=[i for i,x in enumerate(ends) if 3060*840000<=x<3106*840000]
        peak=next((p for p in r['peaks'] if p['slot']==11),None)
        if edition==1412:
            assert peak and abs(peak['gap_ms']-gaps[peak['frame']-1]/84000)<.025
        results.append(dict(frames=len(ids),slot11=peak,
            long_gaps=[(i+1,round(ends[i]/84e6,6),round(gaps[i]/84000,4),
                        round((gaps[i]+gaps[i+1])/84000,4)) for i in ids if gaps[i]>45*84000]))
    return results

def collect(folder,edition):
    files={}
    for path in folder.glob(f'nes-*-debug{edition}*'):
        m=re.fullmatch(fr'nes-(frame|stop|progress|game-last)-debug{edition}( \([1-9]\d*\))?\.(bin|txt)',path.name)
        if m:files.setdefault(m[2] or '',set()).add(m[1])
    suffixes=sorted(files,key=lambda s:int(s[2:-1]) if s else 0)
    assert suffixes and all(len(group)==4 for group in files.values()),files
    result=capture(folder,edition,suffixes)
    runs=result['runs']
    assert len({r['raw_sha256']['frame'] for r in runs})==len(runs)
    return result,measure(folder,edition,suffixes),summary(folder,edition,runs)

def metrics(focus,ed):
    rows=focus['ack_runs']
    return dict(**targets(focus,ed),frames=[r['frames'] for r in rows],
                pair_ms={key:round(mean(r[f'transitions{ed}'][key]['pair_ms'] for r in rows),4)
                         for key in ('13.94','26.13','38.37','50.48','55.43')},
                frames23_25=mean(sum(r['acks_per_second'][23:25]) for r in rows),
                frames55_60=mean(sum(r['acks_per_second'][55:]) for r in rows))

if __name__=='__main__':
    old=json.loads((ROOT/'analysis/nes-hardware1411.json').read_bytes())
    folder=Path(sys.argv[1])
    if '--reference' in sys.argv:
        run,hw,focus=collect(folder,1411)
        assert json.loads(json.dumps(focus))==old['focus']['1411']
        print(metrics(focus,1411))
        print(middle(folder,1411,run['runs']))
    else:
        run,hw,focus=collect(folder,1412)
        data={'1411':old['1411'],'1412':run,'hardware1411':old['hardware1411'],'hardware1412':hw,
              'focus':{'1411':old['focus']['1411'],'1412':focus}}
        data['targets']={k:metrics(v,int(k)) for k,v in data['focus'].items()}
        data['middle']={'1412':middle(folder,1412,run['runs'])}
        print(data['targets'])
        (ROOT/'analysis/nes-hardware1412.json').write_text(json.dumps(data,indent=2)+'\n')
