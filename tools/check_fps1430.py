# SPDX-License-Identifier: MIT
"""Validate vertical wrap placement, active bank contents, and unchanged routes."""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import check_fps1428 as last
from prepare_fps1430 import ARM, BASE, MODES, OUT
from series_fps1429 import WRAPS, seq
import check_fps1429 as prev
from scroll_fps1423 import check as scroll


def wrap(job):
    with patch.multiple(prev,ARM=ARM,BASE=BASE):
        row=prev.wrap(job)
        assert row['old']==row['new']
        return row


def contra(parity):
    a=scroll(BASE,'debug',parity)
    b=scroll(ARM,'debug',parity)
    assert b==scroll(ARM,'release',parity)
    assert a==b, parity
    with_early=scroll(OUT/'shared','debug',parity)
    with_offset=scroll(OUT/'relative','debug',parity)
    assert with_early==with_offset
    assert with_early['map_wire']>a['map_wire']
    del with_early['detail']
    for v in (a,b):
        del v['detail']
    print('PASS contra',parity,a,b,flush=True)
    return dict(prior=a,shared=b,absolute=with_early)


def control(job):
    seq.source.cache_clear()
    with patch.multiple(last,ARM=ARM,BASE=BASE):
        return last.maps(job)


def profile(k):
    with patch.object(last,'ARM',ARM):
        return last.profile(k)


def pictures():
    with ProcessPoolExecutor(4) as pool:
        jobs=[(a,b,p,rev) for rev in (False,True) for a,b in WRAPS for p in (0,1)]
        result=list(pool.map(wrap,jobs))
        checks=list(pool.map(control,[(a,b,p) for a,b in last.WINDOWS for p in (0,1)]))
        comparisons=list(pool.map(contra,(0,1)))
    (ARM/'maps.json').write_text(json.dumps(dict(crossings=result,controls=checks,contra=comparisons),indent=2))


def check():
    sizes={}
    for mode in MODES:
        fw=(ARM/mode/last.base.FIRMWARE).read_bytes()
        assert fw!=(BASE/mode/last.base.FIRMWARE).read_bytes() and len(fw)<=212992
        if mode=='debug':
            for marker in (b'debug',b'DEBUG'):
                assert marker+b'1430' in fw and marker+b'1429' not in fw
        sizes[mode]=len(fw)
    summary=dict(firmware=sizes)
    with ProcessPoolExecutor(3) as pool:
        tests={k:pool.submit(last.prior.route,ARM,k) for k in ('star',*last.prior.prior.AFFECTED)}
        spi=[pool.submit(last.prior.speeds,ARM,m) for m in MODES]
        keys=('friday','moai','shen','dream','yoshi')
        profiles=dict(zip(keys,pool.map(profile,keys),strict=True))
        assert {v['profile'] for v in profiles.values()}==set(last.IDS)
        summary['profiles']=profiles
        summary['routes']={k:t.result() for k,t in tests.items()}
        assert spi[0].result()==spi[1].result()==last.base.load(last.BASE/'verified.json')['spi']['debug']
        summary['cs1_hz']=spi[0].result()['1427']['81']
    with patch.object(last.base,'ARM',ARM):
        summary['slot']=last.base.restore()
    (ARM/'verified.json').write_text(json.dumps(summary,indent=2))
    print('PASS 1430',sizes)


if __name__=='__main__':
    import sys
    with patch.multiple(last,ARM=ARM,OUT=OUT):
        for task in sys.argv[1:] or ['check','pictures']:
            {'pictures':pictures,'check':check,'consumer':last.consumer}[task]()
