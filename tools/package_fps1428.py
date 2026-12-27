# SPDX-License-Identifier: MIT
"""Require the boot-only CS1 diff and both installed profiles before handoff."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
import json
import sys

import package_cart1425 as boards
from package_fps1427 import load, sha, archive, inputs, paths, ports, program, FIRMWARE
from prepare_fps1428 import ARM, OLD, RTL, TREE, OUT, REPO, PRIOR, MODES, IMAGE, TICKS, consumer
from metrics_fps1428 import report

HANDOFF=OUT/'handoff'


def image():
    old,new=inputs(OLD/TREE),inputs(RTL/TREE)
    assert old.keys()==new.keys() and new==inputs(RTL/'fit/inputs')
    assert {name for name in old if old[name]!=new[name]}=={'sink-program.hex'}
    assert bytes.fromhex((RTL/TREE/'sink-program.hex').read_text())==consumer(TICKS)
    assert ports(OLD/'fit')==ports(RTL/'fit') and paths(OLD/'fit')==paths(RTL/'fit')
    return program(ARM,RTL,tree=TREE,filename=IMAGE)


def counts(rows,field):
    result={}
    for key in sorted({v[field] for v in rows}):
        items=[v for v in rows if v[field]==key]
        assert len(items)==4
        nums=Counter(x for v in items for x in v['intervals'])
        assert sum(nums.values())==72
        result[key]=dict(vblank_intervals=dict(sorted(nums.items())),
                         max_show=max(x.get('max_show',x.get('max_show_line')) for x in items),
                         max_ack=max(x.get('max_ack',x.get('max_ack_line')) for x in items))
        if field=='offset_us':
            result[key]['lead_ms']=[min(x['lead_ms'][0] for x in items),max(x['lead_ms'][1] for x in items)]
    return result


def verify():
    info=load(REPO/'analysis/nes-fps1428.json')
    for name,h in info['archives'].items():
        assert sha((HANDOFF/name).read_bytes())==h
        with ZipFile(HANDOFF/name) as z, ZipFile(PRIOR/'handoff'/name.replace('1428','1427')) as prev:
            m=json.loads(z.read('manifest.json'))
            assert m['edition']==1428 and z.testzip() is None
            assert not any(x.startswith('/') or '..' in x.split('/') or
                           x.lower().endswith(('.nes','.nsv','.srm','.sav')) for x in z.namelist())
            changed={x for x in m['files'] if z.read('sd2snes/'+x)!=prev.read('sd2snes/'+x)}
            assert changed=={'firmware.stm',IMAGE}
            debug=m['profile']=='debug'
            assert debug==('DEBUG' in name)
            fw=z.read('sd2snes/firmware.stm')
            assert (b'/sd2snes/nes-%s-debug1428%s.%s' in fw)==debug
            src=ARM/m['profile']/'link/src'
            if debug:
                log=(src/'nes_checkpoint112.c').read_text()
                assert '{"progress","game-last","stop","frame"}' in log and '" (%u)"' in log
            ticks=6000 if debug else 0
            assert f'native_service165,NULL,{ticks},&work.resident' in (src/'nes_runtime_board165.inc').read_text()
            print('PASS',name,h)


def package():
    arm=load(ARM/'verified.json')
    profiles=load(ARM/'profiles.json')
    assert len(arm['routes'])==10 and len(profiles)==5
    assert all(arm['firmware'][m]==(ARM/m/FIRMWARE).stat().st_size<=212992 for m in MODES)
    assert sum(v['count'] for v in arm['maps'])==80
    assert sum(v['warm']['map'] for v in arm['maps'])==30976
    assert all(v['return_to_menu'] for v in arm['routes'].values())
    startup=load(OUT/'center-start.json')
    assert all(len(v)==16 for v in startup.values())
    assert all(v['release_line']==76 and v['show_line']==233 for v in startup['locked'])
    assert all(v['release_line'] is None for v in startup['old'])
    span={k:[min(r['ready_to_ack_ms'] for r in v),max(r['ready_to_ack_ms'] for r in v)] for k,v in startup.items()}
    assert span['locked'][1]-span['locked'][0]<0.1
    timing=counts(load(RTL/'cadence.json').values(),'lead_us')
    assert len(timing)==10 and all(timing[x]['vblank_intervals']=={2:72} for x in (3500,4500,5500))
    beam=counts(load(RTL/'beam.json').values(),'offset_us')
    assert len(beam)==4 and beam[0]['vblank_intervals']=={2:72}
    sink=load(OUT/'center-sink/verified.json')
    assert sink['debug']==sink['release'] and len(sink['debug']['final'])==3
    rollout=load(OUT/'rollout.json')
    assert rollout['debug']['summary']==rollout['release']['summary']
    marker=load(RTL/'marker.json')
    spi=load(RTL/'spi1414/result.json')
    assert marker['phases']==16 and len(spi['phases'])==16
    for name,h in (marker['sources']|spi['sources']).items():
        f=REPO/'tests/nes-functional'/name if name=='spi1277_tb.sv' else RTL/TREE/name
        assert sha(f.read_bytes())==h
    assert inputs(RTL/TREE)==inputs(RTL/'fit/inputs')
    inputs_before=inputs(OLD/TREE)
    assert {n for n,h in inputs(RTL/TREE).items() if h!=inputs_before[n]}=={'sink-program.hex'}
    with patch.object(boards,'TRIALS',{TREE:RTL}):
        updates,checks=boards.verify_boards()
    assert set(updates)=={IMAGE}
    reference=report(Path.home()/'Downloads',1427,range(3))
    HANDOFF.mkdir(exist_ok=True)
    hashes=dict(archive(m,updates,edition=1428,previous=PRIOR,root=ARM,dest=HANDOFF) for m in MODES)
    (HANDOFF/'SHA256.txt').write_bytes(''.join(f'{h}  {n}\n' for n,h in hashes.items()).encode())
    info=dict(edition=1428,base=1427,hardware_reference=reference,hardware_1428=None,
              arm=arm,cs1_restore=profiles,board=checks,port_paths=paths(RTL/'fit'),
              marker=marker,spi=spi,consumer=sink,reset_offsets=startup,ready_to_ack_ms=span,
              ticks=TICKS,stage_sweep=load(OUT/'sweep.json'),arrival_sweep=timing,beam=beam,
              model='Two warmups, 18 intervals x 4 scroll sequences. Nominal NTSC, 11 ms reception/plan, 12 us transaction setup. Synthetic tile payload. No measured 1428 FPS.',
              rollout_1427=rollout['debug']['summary'],archives=hashes)
    (REPO/'analysis/nes-fps1428.json').write_bytes((json.dumps(info,indent=2)+'\n').encode())
    verify()


if __name__=='__main__':
    for step in sys.argv[1:] or ['image','package']:
        {'image':image,'package':package,'verify':verify}[step]()
