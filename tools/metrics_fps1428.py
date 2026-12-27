# SPDX-License-Identifier: MIT
"""Compare physical 1427/1428 Star Soldier runs over [16 s,54 s)."""
from collections import Counter
from pathlib import Path
import argparse
import json
from star_cart1424 import CRC, HZ, read_ledger


def report(folder,edition,indices):
    rows=[]
    for i in indices:
        d,gaps,ends,ticks,h=read_ledger(folder,edition,i,board=0x81,crc=CRC)
        intervals=[v for v,t in zip(gaps,ends,strict=True) if 16*HZ<=t<54*HZ]
        cadence=Counter(round(60*x/HZ) for x in intervals)
        n=len(intervals)
        assert n>0
        split=next((v for v in d['peaks'] if v['generation']==1483),None)
        rows.append(dict(index=i,sha256=h,frames_60s=d['frames'],ticks=ticks,
                         first_ack_ms=round(gaps[0]*1000/HZ,4),acks=n,fps=round(n/38,5),
                         estimated_vblanks=dict(sorted(cadence.items())),
                         two_pct=round(cadence[2]*100/n,3),
                         over45=sum(x*1000>45*HZ for x in intervals),
                         under23=sum(x*1000<23*HZ for x in intervals),
                         max_gap_ms=round(max(intervals)*1000/HZ,4),generation1483=split))
    return dict(edition=edition,window_s=[16,54],runs=rows,
                pooled_fps=round(sum(x['acks'] for x in rows)/(38*len(rows)),5))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--folder',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--edition',type=int,choices=(1427,1428),default=1428)
    p.add_argument('--indices',nargs='+',type=int,default=[0,1,2])
    args=p.parse_args()
    print(json.dumps(report(args.folder,args.edition,args.indices),indent=2))
