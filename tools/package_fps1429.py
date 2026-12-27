# SPDX-License-Identifier: MIT
"""Publish the ARM-only comparison with hardware and model results separated."""
from collections import Counter
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
from zlib import crc32
import json
import sys

from metrics_fps1428 import report
from package_fps1427 import sha,load,archive,FIRMWARE
from prepare_fps1428 import REPO
from prepare_fps1429 import ARM,BASE,MODES,OUT,PRIOR,RTL,TREE

HANDOFF=OUT/'handoff'
REPORT=REPO/'analysis/nes-fps1429.json'


def timing():
    data=load(ARM/'beam.json')
    assert len(data)==48
    results={}
    for edition in (1428,1429):
        assert (OUT/str(edition)/TREE/'sink-program.hex').read_bytes()==(RTL/TREE/'sink-program.hex').read_bytes()
        rows=[v for k,v in data.items() if k.startswith(str(edition)+'-')]
        assert len(rows)==24 and all(v['marker']==76 and len(v['intervals'])==18 for v in rows)
        def stats(group):
            counts=Counter(n for v in group for n in v['intervals'])
            return dict(cadence=dict(sorted(counts.items())),max_show=max(v['max_show'] for v in group),
                        max_ack=max(v['max_ack'] for v in group))
        results[edition]=dict(total=stats(rows),
            offsets={x:stats([v for v in rows if v['offset_us']==x]) for x in (-500,0,500)},
            starts={x:stats([v for v in rows if v['start'] in (x,x+1)]) for x in (1038,1982,2222,2462)})
    for k,v in data.items():
        if k.startswith('1428-'):
            w=data['1429-'+k[5:]]
            assert (v['start'],v['offset_us'])==(w['start'],w['offset_us'])
            assert sum(w['intervals'])<=sum(v['intervals'])
    return results


def verify():
    info=load(REPORT)
    for name,digest in info['archives'].items():
        assert sha((HANDOFF/name).read_bytes())==digest
        with ZipFile(HANDOFF/name) as z,ZipFile(PRIOR/'handoff'/name.replace('1429','1428')) as prev:
            m=json.loads(z.read('manifest.json'))
            assert m['edition']==1429 and z.testzip() is None
            assert not any(x.startswith('/') or '..' in x.split('/') or
                           x.lower().endswith(('.nes','.nsv','.srm','.sav')) for x in z.namelist())
            assert set(z.namelist())==set(prev.namelist())
            changed={x for x in m['files'] if z.read('sd2snes/'+x)!=prev.read('sd2snes/'+x)}
            assert changed=={'firmware.stm'}
            for path,h in m['files'].items():
                assert sha(z.read('sd2snes/'+path))==h
            mode=m['profile']
            debug=mode=='debug'
            assert debug==('DEBUG' in name)
            fw=z.read('sd2snes/firmware.stm')
            assert fw==(ARM/mode/FIRMWARE).read_bytes()
            size,crc,inv=unpack_from('<III',fw,8)
            assert fw[:4]==b'STM3' and size+512==len(fw)<=212992 and crc32(fw[512:])==crc==inv^0xffffffff
            assert (b'/sd2snes/nes-%s-debug1429%s.%s' in fw)==debug
            src=ARM/mode/'link/src'
            if debug:
                log=(src/'nes_checkpoint112.c').read_text()
                assert '{"progress","game-last","stop","frame"}' in log and '" (%u)"' in log
            ticks=6000 if debug else 0
            assert f'native_service165,NULL,{ticks},&work.resident' in (src/'nes_runtime_board165.inc').read_text()
            print('PASS',name,digest)


def package():
    old=load(REPO/'analysis/nes-fps1428.json')
    for name,digest in old['archives'].items():
        assert sha((PRIOR/'handoff'/name).read_bytes())==digest
    arm=load(ARM/'verified.json')
    assert len(arm['profiles'])==5 and arm['boot_cases_per_link']==25
    assert len(arm['routes'])==10 and all(v['return_to_menu'] for v in arm['routes'].values())
    assert arm['cs1_hz']==old['arm']['cs1_hz']
    assert all(arm['firmware'][m]==(ARM/m/FIRMWARE).stat().st_size<=212992 for m in MODES)
    assert all((BASE/m/FIRMWARE).read_bytes()!=(ARM/m/FIRMWARE).read_bytes() for m in MODES)
    guards=load(ARM/'guards.json')
    assert len(guards)==4 and all(v['cold_after']==['stop','identity'] for v in guards)
    probe=load(ARM/'probe.json')
    assert len(probe['cap'])==12 and not probe['empty']
    pictures=load(ARM/'maps.json')
    assert pictures['controls']==old['arm']['maps']
    forward=[v for v in pictures['crossings'] if not v['reverse']]
    assert sum(v['frames'] for v in forward)==192
    assert sum(v['frames'] for v in pictures['crossings'])==384
    assert all(sum(v['new']['edge'])<sum(v['old']['edge']) for v in forward)
    totals={k:dict(warm_map=sum(v[k]['warm'] for v in forward),edge_map=sum(sum(v[k]['edge']) for v in forward),
                   output_e1_e9=sum(v[k]['e1']+v[k]['e9'] for v in forward)) for k in ('old','new')}
    sink=load(OUT/'center-sink/verified.json')
    assert sink['debug']==sink['release'] and len(sink['debug']['final'])==3
    beam=timing()
    reference=report(Path.home()/'Downloads',1428,range(3))
    HANDOFF.mkdir(exist_ok=True)
    hashes=dict(archive(m,{},edition=1429,previous=PRIOR,root=ARM,dest=HANDOFF) for m in MODES)
    (HANDOFF/'SHA256.txt').write_bytes(''.join(f'{h}  {n}\n' for n,h in hashes.items()).encode())
    info=dict(edition=1429,base=1428,hardware_reference=reference,hardware_1429=None,
              arm=arm,guards=guards,probe=probe,consumer=sink,pictures=pictures,
              forward_bytes=totals,timing=beam,archives=hashes,
              model='Two warmups, 18 intervals per sample, 4 scenes x 2 parities x 3 timing offsets. 5.25 MHz, 12 us setup, 11 ms reception/plan, periodic producer, synthetic CHR payload in the 65816 replay. Physical FPS unknown.')
    REPORT.write_bytes((json.dumps(info,indent=2)+'\n').encode())
    verify()


if __name__=='__main__':
    (verify if sys.argv[1:]==['verify'] else package)()
