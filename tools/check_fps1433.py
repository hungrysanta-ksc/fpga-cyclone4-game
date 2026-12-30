# SPDX-License-Identifier: MIT
"""Regress the linked ARM with the two alternating maps and injected STOP/stale receipts."""
from concurrent.futures import ProcessPoolExecutor
import json
from unittest.mock import patch

import check_fps1431 as links
import ring_fps1430 as ring
from prepare_fps1433 import ARM, BASE, MODES, ACTIVE, RETIRED, WAVE, OUT
from package_fps1427 import FIRMWARE, sha


def plain(i, source=ring.sample):
    # Only wave profiles interpret this field as a displacement.
    p,pattern,rgb=source(i)
    p[4]=[word&~(31<<15) for word in p[4]]
    return p,pattern,rgb


def profile(job):
    mode,boards=job
    active=set(ACTIVE)
    if set(boards)<=active:
        is_wave=boards[0] in WAVE
        assert all((b in WAVE)==is_wave for b in boards)
        with patch.multiple(ring,BASE=BASE,ARM=ARM,ACTIVE=active,sample=plain if is_wave else ring.sample):
            _,proof=ring.run(job)
            for b in boards:
                item=proof[f'{b:02x}']
                item['fallback_vs_1432']=item.pop('fallback_1429')
                if is_wave or b in (0x7c,0xb7):
                    a,z=(ring.Trial(root,mode,ring.layout(root,mode)) for root in (BASE,ARM))
                    if is_wave:
                        p=plain(2)[0]
                        p[4][-1]|=31<<15
                        for r in (a,z):
                            ring.start(r,b,[p])
                            assert r.play_frame(1) and ring.state(r)==(0,0)
                        assert a.trace==z.trace and a.calls==z.calls
                        item['last_line_wave_unchanged']=True
                    else:
                        item['fallback_vs_1432']['compact']=ring.fallback(z,a,b,'compact')
        return proof
    assert active.isdisjoint(boards)
    old,new=(ring.Trial(root,mode,ring.layout(root,mode)) for root in (BASE,ARM))
    result={}
    for board in boards:
        for m in (old,new):
            ring.start(m,board,[ring.negative('ordinary')])
            assert m.play_frame(1)
        assert ring.state(old)==ring.state(new) and old.trace==new.trace and old.calls==new.calls,board
        result[f'{board:02x}']='ordinary-identical'
    return result


def game(key):
    with patch.multiple(links,BASE=BASE,ARM=ARM):
        links.check(key)
        links.interchange(key)
    return json.loads((ARM/(key+'.json')).read_bytes())


def main():
    regular=tuple(b for b in ACTIVE if b not in WAVE)
    groups=[(0x95,),WAVE,(0x7c,0xb7)]
    regular=tuple(b for b in regular if b not in (0x95,0x7c,0xb7))
    groups+=[regular[i:i+4] for i in range(0,len(regular),4)]+[RETIRED]
    jobs=[(mode,group) for mode in MODES for group in groups]
    checks={mode:{} for mode in MODES}
    with ProcessPoolExecutor(6) as pool:
        for (mode,group),proof in zip(jobs,pool.map(profile,jobs),strict=True):
            checks[mode].update(proof)
            print('PASS',mode,group[:2],len(group),flush=True)
        tests=dict(zip(('dqk','dq337'),pool.map(game,['dqk','dq337']),strict=True))
    assert checks['debug']==checks['release'] and len(checks['release'])==73
    report=dict(controls=len(RETIRED),per_mode_images=len(ACTIVE)*len(ring.HINTS),
                firmware={m:sha((ARM/m/FIRMWARE).read_bytes()) for m in MODES},
                active={k:v for k,v in checks['debug'].items() if isinstance(v,dict)},
                same_debug_release=True,restore_1432_1433_both_ways=tests,
                scope='Shared replay with X split, Y jumps and wraps. Synthetic credits. Other profiles compared on one ordinary frame.')
    (OUT/f'checks-{ARM.name}.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
