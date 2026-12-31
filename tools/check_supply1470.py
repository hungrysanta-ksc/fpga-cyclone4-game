# SPDX-License-Identifier: MIT
"""Independent pixel reconstruction and conditional ROM-service comparison."""
from play_fps1470 import OUT, BASE, CRC, rom
from rtl_fps1470 import N
from plan_cart1106 import fields
from check_battle1467 import c,b
from supply_fps1427 import demand, service, PERIOD
from unittest.mock import patch
import json, sys
from hashlib import sha256
from statistics import mean


def poses():
    pattern=rom(CRC).read_bytes()[16+262144:]
    assert len(pattern)==262144
    frames=[]
    for i in range(N):
        p=fields(f'idle{i}',OUT=OUT,edition=1338)
        pix=bytes(int(v,16) for _,_,y,x,v in map(bytes.split,(OUT/f'idle{i}-pins.txt').read_bytes().splitlines())
                  if 8<=int(y,16)<232 and 2<=int(x,16)<258)
        assert len(pix)==57344
        frames.append((p,pattern,pix))
    return frames


def linked(root,mode,frames):
    runner=c.Trial(root,mode,c.layout(root,mode))
    tx=[]
    step=runner.play_frame
    def frame(n):
        start=len(runner.trace)
        ok=step(n)
        tx.append([bytes(q) for q in runner.trace[start:]])
        return ok
    with patch.object(runner,'play_frame',frame),patch.object(c,'picture',b.fold),patch.object(c.video,'upload',b.masked):
        result=c.play(runner,162,frames,False,dirty_pages=[255]*N)
    assert len(tx)==N
    result['tiles']=[demand(row)[0] for row in tx]
    return result,tx


def timing(tx):
    summary={}
    for variant in ('prior','new1','new2'):
        slots=[tuple(map(int,s.split())) for s in (OUT/variant/'slot-slots.txt').read_text().splitlines()]
        assert slots[0][0]>=0 and slots[-1][1]<PERIOD
        times=[]
        for row in tx:
            _,req,tail=demand(row)
            samples=[service(slots,req,tail,phase*PERIOD//32)['service_ms'] for phase in range(32)]
            times.append([round(mean(samples),4),max(samples)])
        summary[variant]=times
    return summary


if __name__=='__main__':
    trial=sys.argv[1]
    frames=poses()
    report,tx=linked(BASE/'trial','release',frames)
    for mode in ('release','debug'):
        other,packets=linked(OUT/trial,mode,frames)
        assert report==other
        print(mode,report['pixels_sha256'],[r['rom_reads'] for r in report['tiles']],flush=True)
    if (OUT/'supply.json').exists():
        report['service_ms']=timing(tx)
    (OUT/trial/'idle.json').write_text(json.dumps(report,indent=2))
