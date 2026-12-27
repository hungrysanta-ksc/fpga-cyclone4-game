# SPDX-License-Identifier: MIT
"""Validate vertical wrap placement, active bank contents, and unchanged routes."""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import check_fps1428 as last
from measure_fps1427 import replay
from prepare_fps1429 import ARM, BASE, MODES, OUT
from series_fps1429 import extra, WRAPS, seq, SERIES


def wrap(job):
    start,end,phase,reverse=job
    keys=range(start+phase,end,2)
    if reverse:
        keys=keys[::-1]
    seq.source.cache_clear()
    with extra():
        before=list(replay(BASE,'debug',keys))
        after=list(replay(ARM,'debug',keys))
        assert after==list(replay(ARM,'release',keys))
    for a,b in zip(before,after,strict=True):
        assert a['slots']==b['slots']
        # A split E9 adds its header and trailer, not another tile.
        assert (a['e9']-b['e9'])%8==0
        # Palette splitting depends on queue occupancy. Its packet count
        # can change, but the raw CGRAM, OAM and displayed pixels were
        # checked on every replay. Charge any extra header in total E1.
        assert ((a['e1']-a['map'])-(b['e1']-b['map']))%19==0
    # Locate the NES edge from captured PPU scroll, not wall-clock time.
    coarse=[(int.from_bytes((SERIES/f'{k}.bin').read_bytes()[30:32],'little')>>5)&31 for k in keys]
    edge,=[i for i in range(1,len(keys)) if abs(coarse[i]-coarse[i-1])==29]
    assert 2<=edge<len(keys)-1
    def cost(rows):
        return dict(edge=[rows[i]['map'] for i in (edge,edge+1)],
                    warm=sum(x['map'] for x in rows[2:]),e1=sum(x['e1'] for x in rows[2:]),
                    e9=sum(x['e9'] for x in rows[2:]))
    print(keys[0],keys[edge],cost(before),cost(after),flush=True)
    return dict(start=keys[0],reverse=reverse,frames=len(keys),edge=keys[edge],
                old=cost(before),new=cost(after))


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
    (ARM/'maps.json').write_text(json.dumps(dict(crossings=result,controls=checks),indent=2))


def check():
    sizes={}
    for mode in MODES:
        fw=(ARM/mode/last.base.FIRMWARE).read_bytes()
        assert fw!=(BASE/mode/last.base.FIRMWARE).read_bytes() and len(fw)<=212992
        if mode=='debug':
            for marker in (b'debug',b'DEBUG'):
                assert marker+b'1429' in fw and marker+b'1428' not in fw
        sizes[mode]=len(fw)
    with patch.object(last,'ARM',ARM):
        summary=dict(firmware=sizes,boot_cases_per_link=last.handshake())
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
    print('PASS 1429',sizes)


if __name__=='__main__':
    import sys
    with patch.multiple(last,ARM=ARM,OUT=OUT):
        for task in sys.argv[1:] or ['check','pictures']:
            {'pictures':pictures,'check':check,'consumer':last.consumer}[task]()
