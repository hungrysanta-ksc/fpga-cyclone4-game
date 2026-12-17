"""Translate joined M4 transactions to the existing 12 ns RTL replay clock."""
import argparse,json,math
from pathlib import Path

def stage(src,work):
    reference=json.loads((src/'events.json').read_text())
    result=[r for r in reference if r[0]<3]
    timing={}
    for line in (work/'schedule.jsonl').read_text().splitlines():
        row=json.loads(line);gen=row['gen'];events=row['events']
        old=[e for e in reference if e[0]==gen-904]
        assert [(e[2],e[3]) for e in old]==[(e[0],e[1]) for e in events]
        first=events[0];prior_end=first[2];elapsed=0
        for e,ref in zip(events,old):
            # Subtract the wire interval already charged by fixture(). Its
            # absolute due edges come from measured master ticks on the CPU.
            elapsed+=math.ceil((e[2]-prior_end)*1e9/(21477272*12))
            result.append([gen-904,elapsed,*ref[2:]])
            actual_wire=math.ceil((e[3]-e[2])*1e9/(21477272*12))
            elapsed+=actual_wire-(13+256*e[1]);prior_end=e[3]
        timing[gen]=dict(prefix=first[2]-row['commit'],total=row['end']-row['commit'])
    (work/'rtl-events.json').write_text(json.dumps(result))
    (work/'timing.json').write_text(json.dumps(timing,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('src',type=Path);p.add_argument('work',type=Path)
    a=p.parse_args();stage(a.src,a.work)
