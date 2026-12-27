# SPDX-License-Identifier: MIT
"""Sensitivity to the release line with an independent periodic capture clock.

Model 232 completed lines on a non-stalling NES. Re-evaluate the offset
against the actual previous ACK at each display. No ACK retiming, no limit
on the number of VBlanks the 65816 can use. Not a full capture simulation.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

from cadence_fps1428 import driver, samples, ARM, WINDOWS, RTL, TREE


def measure(job):
    first,offset=job
    run=driver.cpu.run
    instrument=driver.instrument

    def cs1(*args,**kwargs):
        kwargs['board']=0x81
        return run(*args,**kwargs)

    def anchored(script):
        s=instrument(script)
        token='if generation>=2 then ready='
        assert s.count(token)==1
        s=s.replace(token,"""if generation>=2 then
          local t=emu.getState().masterClock
          local phase=(assert(marker)+232*1364+OFFSET-t)%357366
          event('lead',phase)
          ready=phase+""".replace('OFFSET',str(round(offset*21.47727))))
        return 'local marker\n'+s+"""
cb(w,0x7000,0x7000,function(a,v)
  if v==65 then assert(not marker); marker=emu.getState().masterClock; event('release') end
end)
"""

    # Two full bank warmups. Charge real E0/E1/E8/E9 and overlapping
    # pre-SEAL input transactions at 5.25 MHz, 12 us setup per transfer.
    with patch.multiple(driver,root=lambda _:ARM,scenes=samples,OUT=RTL/'beam',RTL=RTL,
                        TREE=TREE,instrument=anchored),patch.object(driver.cpu,'run',cs1):
        key,rows=driver.test((first,'phase'+str(offset),11000,12),charge_preseal=True)
    entries=[q.split() for q in (RTL/'beam/timed'/key/'events').read_text().splitlines()]
    marker,=[int(q[2]) for q in entries if q[0]=='release']
    leads=[int(q[3])/21477.27 for q in entries if q[0]=='lead'][:-1]
    assert len(leads)==len(rows)==18 and marker==76
    show=[v['line'][0] for v in rows]
    assert all(225<=x<=261 for x in show)
    return key,dict(start=first,offset_us=offset,marker=marker,
                    lead_ms=[round(min(leads),3),round(max(leads),3)],
                    intervals=[v['vb'] for v in rows],max_show=max(show),
                    max_ack=max(v['ack_line'] for v in rows))


if __name__=='__main__':
    jobs=[(i+j,us) for i,_ in WINDOWS for j in range(2) for us in (-500,0,500,1000)]
    with ProcessPoolExecutor(3) as pool:
        results=dict(pool.map(measure,jobs))
    (RTL/'beam.json').write_text(json.dumps(results,indent=2))
