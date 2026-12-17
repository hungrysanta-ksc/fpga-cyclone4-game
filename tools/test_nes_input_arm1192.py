# SPDX-License-Identifier: MIT
"""Exercise the display/input boundary on the actual linked ARM consumer."""
import argparse
import json
from pathlib import Path
from nes_input_oracle1192 import Oracle

def run(out, ready):
    cpu=Oracle(out,ready)
    seeds=sorted(cpu.gaps)
    g=963 if 963 in seeds else seeds[0]
    # Directed timestamps cover relative producer/ack order. Continuous 69-frame
    # timing comes from Mesen, not from these explicitly constructed guards.
    passing={}
    for name,previous_ack,capture in [('no_wait',0,2000),('partial',90000,2000),
                                      ('whole_end',460000,2000),('capture_after_ack',40000,50000)]:
        for borrow in (False,True):
            req=dict(gen=g,start=0,ack=previous_ack,capture=capture,borrow=borrow)
            r=cpu.request(req)
            assert r['commit'] is not None and r['end_d2'] is not None
            assert all(a[2]<b[1] for a,b in zip(cpu.trace,cpu.trace[1:]))
            assert next(a[1] for a in cpu.trace if a[0]=='D3')>=r['rearm']
            assert r['first_input']>=r['first_ready']
            assert [x[3] for x in cpu.trace if x[0]=='D2']==list(range(17))
            if not borrow or name in ('no_wait','capture_after_ack'):
                assert r['early_blocks']==0
            elif name=='whole_end':
                assert r['early_blocks']==16 and r['end_d2']<previous_ack
            else:
                assert 0<r['early_blocks']<16
            passing[name+('_borrow' if borrow else '_serial')]=r
    faults={}
    for fault in ('identity','rearm_crc','crc','token','stop'):
        r=cpu.request(dict(gen=g,start=0,ack=90000,capture=1000,borrow=True,fault=fault))
        assert r['commit'] is None and r['commit_d2'] is None and 'D3' not in r['counts']
        if fault=='identity': assert r['ea'] is None
        if fault=='stop': assert cpu.index==3 and r['ea'] is None
        faults[fault]=r
    # Caller performs COMMON reset (new run); receive original ROM input again.
    after=cpu.request(dict(gen=g,start=0,ack=0,capture=1000,borrow=True))
    assert after['commit'] and after['counts']['D2']==17
    report=dict(generation=g,cases=passing,rejected=faults,after_reset=after)
    (out/'guards.json').write_text(json.dumps(report,indent=2))
    print('ARM old E0/EA/E8 + D0/D1/D2/D3: 8 normal, 5 fail-stop, 1 clean restart.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('ready',type=Path);a=p.parse_args();run(a.out,a.ready)
