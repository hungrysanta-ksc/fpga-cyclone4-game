# SPDX-License-Identifier: MIT
"""Count all distinct timed KURO7 runs. Keep 1407 as the physical reference."""
from hardware_fps1379 import ROOT,Path,measure,capture,sys,json
from hardware_fps1406 import summary,targets
from statistics import mean
import re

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
    old=json.loads((ROOT/'analysis/nes-hardware1407.json').read_bytes())
    folder=Path(sys.argv[1])
    if '--reference' in sys.argv:
        run,hw,focus=collect(folder,1407)
        assert json.loads(json.dumps(focus))==old['focus']['1407']
        print(metrics(focus,1407))
    else:
        run,hw,focus=collect(folder,1411)
        data={'1407':old['1407'],'1411':run,'hardware1407':old['hardware1407'],'hardware1411':hw,
              'focus':{'1407':old['focus']['1407'],'1411':focus}}
        data['targets']={k:metrics(v,int(k)) for k,v in data['focus'].items()}
        print(data['targets'])
        (ROOT/'analysis/nes-hardware1411.json').write_text(json.dumps(data,indent=2)+'\n')
