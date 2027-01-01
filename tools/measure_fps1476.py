# SPDX-License-Identifier: MIT
"""Aggregate the archived 1474 / 1475 physical last-RUN bins for context."""
from pathlib import Path
import csv,json
BASE=Path(__file__).resolve().parents[2]/'probes/nes-window1475'


def physical():
    with (BASE/'tmnt2-1474-1475.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    stats={}
    for version,name in [(1474,'measured'),(1475,'physical1475')]:
        runs=json.loads((BASE/(name+'.json')).read_bytes())
        attack=[]
        for i,run in enumerate(runs,1):
            rows=[r for r in table if int(r['판본'])==version and int(r['회차'])==i]
            assert run['edition']==version and run['crc']=='1f590c8c' and not run['failed']
            assert [int(r['표시ACK']) for r in rows]==[b['frames'] for b in run['bins']]
            if i in (2,5):
                assert [int(r['시작초']) for r in rows[-2:]]==[50,55]
                attack.extend(run['bins'][-2:])
        n=sum(b['frames'] for b in attack)
        stats[version]=dict(five_run_fps=sum(r['60']['ack'] for r in runs)/300,
                    slot2_attack_last10_fps=n/20,slot2_attack_last10_ack=n,
                    over60=sum(int(r['60ms초과수']) for r in table if int(r['판본'])==version
                               and int(r['회차']) in (2,5) and int(r['시작초'])>=50),
                    per_ack={k:round(sum(b[k] for b in attack)/n,3)
                             for k in ('map_dirty','tile_bytes','receive_ms','plan_ms','seal_ms')})
    return stats


if __name__=='__main__':print(physical())
