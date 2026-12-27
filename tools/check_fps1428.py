# SPDX-License-Identifier: MIT
"""CS1 cold-release routing, retained game images, and steady-state comparisons."""
import json
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch

import handshake_fps1418 as boot
import check_fps1427 as prior
import package_fps1427 as base
import movie_cart1425 as movie
from measure_fps1427 import WINDOWS, replay
from prepare_fps1428 import ARM, BASE, OUT, RTL, TREE, IDS, MODES


def maps(job):
    start,end,offset=job
    keys=range(start+offset,end,2)
    ref=list(replay(BASE,'debug',keys))
    for mode in MODES:
        rows=list(replay(ARM,mode,keys))
        assert ref==rows
    return dict(start=keys[0],count=len(keys),pixels_checked_per_build=len(keys)*57344,
                warm={n:sum(v[n] for v in ref[2:]) for n in ref[0] if n!='slots'})


def consumer():
    with patch.object(movie,'ARM',ARM):
        stats=movie.consume(base.scenes.NEW,1427,['star1600','star2439','star1600'],
                            RTL/TREE,0x81,OUT/'center-sink')
    (OUT/'center-sink/verified.json').write_text(json.dumps(stats,indent=2))
    print('PASS 65816',stats)


def handshake():
    # Retest the earlier boards together with all five new profiles.
    with patch.object(boot,'AXD_IDS',(*boot.AXD_IDS,*IDS)):
        a,b=[boot.check(ARM,m) for m in MODES]
    assert a==b
    for board in IDS:
        assert a[f'axd-{board:02x}']['resume_at']==[65]
    print('PASS boot',len(a),flush=True)
    return len(a)


def profile(key):
    import check_boards1364 as old
    import check_fps1408 as linked
    from zlib import crc32
    name,crc=old.GAMES[key]
    board=old.CARTS[name][0]
    raw=old.rom(key).read_bytes()
    assert crc32(raw)==crc
    scene,=[s for s,v in old.SCENES.items() if v==key]
    sample=(old.prior(key)/(scene+'-gameplay.bin')).read_bytes()
    assert len(sample)==21264
    with patch.multiple(linked,GAMES={key:(board,TREE,len(sample)//8)},rom=old.rom):
        linked.check(ARM,key)
    battery=bool(raw[6]&2)
    for mode in MODES:
        assert base.state(board,crc,len(raw)-16,len(sample),root=ARM,mode=mode,
                          has_battery=battery,header_battery=battery,expect_sync=True,
                          check_lengths=True,gameplay=sample)==sample
    return dict(profile=board,slot_bytes=len(sample),battery=battery)


def profiles():
    keys=('friday','moai','shen','dream','yoshi')
    with ProcessPoolExecutor(2) as pool:
        result=dict(zip(keys,pool.map(profile,keys),strict=True))
    assert {v['profile'] for v in result.values()}==set(IDS)
    (ARM/'profiles.json').write_text(json.dumps(result,indent=2))
    print('PASS profiles',result)


def check():
    sizes={}
    for mode in MODES:
        fw=(ARM/mode/base.FIRMWARE).read_bytes()
        assert fw!=(BASE/mode/base.FIRMWARE).read_bytes() and len(fw)<=212992
        if mode=='debug':
            for marker in (b'debug',b'DEBUG'):
                assert marker+b'1428' in fw and marker+b'1427' not in fw
        sizes[mode]=len(fw)
    summary=dict(firmware=sizes,boot_cases_per_link=handshake())
    with ProcessPoolExecutor(4) as pool:
        tests={k:pool.submit(prior.route,ARM,k) for k in ('star',*prior.prior.AFFECTED)}
        spi=[pool.submit(prior.speeds,ARM,m) for m in MODES]
        shots=[pool.submit(maps,(i,j,p)) for i,j in WINDOWS for p in range(2)]
        summary['routes']={k:t.result() for k,t in tests.items()}
        assert spi[0].result()==spi[1].result()==base.load(BASE/'verified.json')['spi']['debug']
        summary['cs1_hz']=spi[0].result()['1427']['81']
        summary['maps']=[s.result() for s in shots]
    with patch.object(base,'ARM',ARM):
        summary['slot']=base.restore()
    (ARM/'verified.json').write_text(json.dumps(summary,indent=2))
    print('PASS 1428',sizes)


if __name__=='__main__':
    import sys
    for k in sys.argv[1:] or ['check']:
        {'check':check,'consumer':consumer,'profiles':profiles}[k]()
