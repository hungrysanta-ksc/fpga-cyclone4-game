# SPDX-License-Identifier: MIT
"""Verify the two deployed M5U profiles and the unchanged ARM routes."""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

import check_fps1431 as prior
import ring_fps1430 as ring
from prepare_fps1432 import BASE, ARM, IDS, MODES, OUT


def links(key):
    if key in MODES:
        # Use the original clock probe, against its 1430 control.
        with patch.object(prior,'ARM',ARM):
            rates=prior.clocks(key)
        assert rates==json.loads((BASE/(key+'.json')).read_bytes())
        return len(rates)
    with patch.multiple(prior,ARM=ARM,BASE=BASE):
        prior.check(key)
        prior.interchange(key)
        return json.loads((ARM/(key+'.json')).read_bytes())


def profiles(job):
    mode,boards=job
    if not set(boards).intersection(IDS):
        # Fourteen earlier profiles already use the ring in 1431.
        # Compare their physical placement as well as every wire byte.
        a,b=(ring.Trial(root,mode,ring.layout(root,mode)) for root in (BASE,ARM))
        for board in boards:
            for runner in (a,b):
                ring.start(runner,board,[ring.negative('ordinary')])
                assert runner.play_frame(1),board
            assert ring.state(a)==ring.state(b) and a.trace==b.trace and a.calls==b.calls,board
        return list(boards)
    with patch.multiple(ring,BASE=BASE,ARM=ARM,ACTIVE=set(IDS)):
        mode,rows=ring.run(job)
    for entry in rows.values():
        entry['fallback_vs_1431']=entry.pop('fallback_1429')
    return rows


if __name__=='__main__':
    others=tuple(b for b in range(0x7c,0xc5) if b not in IDS)
    jobs=[(mode,group) for mode in MODES for group in (IDS,others)]
    checks=['dqk','dq337',*MODES]
    with ProcessPoolExecutor(4) as pool:
        report=dict(zip(checks,pool.map(links,checks),strict=True))
        results=list(pool.map(profiles,jobs))
    assert results[:2]==results[2:] and len(results[0])==2 and len(results[1])==71
    report.update(saved_states_both_ways=True,unchanged_profiles=len(others),
                  debug_release_match=True,ring_controls=results[0])
    (OUT/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
