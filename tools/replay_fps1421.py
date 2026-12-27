# SPDX-License-Identifier: MIT
"""Run the same 65816 sink and SPI conditions for each ARM policy."""
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json,sys
from prepare_fps1421 import ARM, BASE, RTL, TREE, OUT
import replay_fps1418 as cpu
import stream_fps1417 as stream
from late_fps1420 import late
from verify_fps1417 import scenes as earlier

PHASES=((4000,4),(9000,8),(13000,12),(17000,16),(23000,16),(25000,16),(27000,16),
        (29000,16),(31000,16),(33000,16),(35000,16),(37000,16))

def root(k):
    k=k.removesuffix('_spi')
    return BASE if k=='fixed' else OUT/k

def scenes(name):
    if name in ('mid','mid2'):
        from capture_fps1421 import mid
        return mid(2315+(name=='mid2'))
    if name=='ten':return stream.series(2987,3,10)
    if name in ('even','odd'):return late(3458+(name=='odd'))
    return earlier(name)

def one(job):
    scene,k,hold,extra=job
    label=f'{scene}-{k}-{hold}-{extra}'
    path=OUT/'timed'/label
    target=OUT/f'{label}.json'
    if target.exists():return json.loads(target.read_text())
    if k=='fixed' and scene not in ('mid','mid2'):
        ref=OUT.parent/'nes-window1420'/target.name
        if ref.exists():return json.loads(ref.read_text())
    with patch.multiple(cpu,root=root,scenes=scenes,OUT=OUT):
        name,rows=cpu.test(job,charge_preseal=k.endswith('_spi'))
    assert name==label
    events=[s.split() for s in (path/'events').read_text().splitlines()]
    end=[int(e[1]) for e in events if e[0]=='final']
    assert len(end)==len(rows)+2
    for row,lo,hi in zip(rows,end[1:-1],end[2:],strict=True):
        group=[e for e in events if lo<int(e[1])<=hi]
        seal=next(int(e[1]) for e in group if e[0]=='head' and e[4]=='3')
        uploads=[e for e in group if e[0]=='dma' and e[3]!='128']
        display=next(int(e[1]) for e in group if e[0]=='mapbase')
        receipt=max(int(e[1]) for e in group if e[0]=='retire' and e[4]=='7')
        assert receipt<seal<display<hi
        row['pre_bytes']=sum(int(e[4]) for e in uploads if int(e[1])<seal)
        row['seal_to_first_upload']=round((next(int(e[1]) for e in uploads if int(e[1])>seal)-seal)/21477.27,4)
        row['display_ms']=round((display-lo)/21477.27,4)
        row['receipt_to_display']=round((display-receipt)/21477.27,4)
    target.write_text(json.dumps(rows,indent=2))
    return rows

def key(scene,k,h,o):
    return f'{scene}-{k}-{h}-{o}'

if __name__=='__main__':
    keys,tests,phases=sys.argv[1:]
    jobs=[(s,k,*PHASES[int(i,16)]) for i in phases for k in keys.split(',') for s in tests.split(',')]
    with ProcessPoolExecutor(4) as pool:
        for j,r in zip(jobs,pool.map(one,jobs)):
            print('PASS',key(*j),sum(q['vb'] for q in r),round(sum(q['ack'] for q in r),3),flush=True)
