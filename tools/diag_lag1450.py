# SPDX-License-Identifier: MIT
"""Check the actual LAG 65816 window registers and masked-edge visibility.

Default compares the stock 1448 receiver. Optional argument is a candidate
directory containing debug/link and release/link. Pass matching ARM builds
only. No ROM, save or source frame is written to the report.
"""
from hashlib import sha256
import json
import sys
from pathlib import Path
from unittest.mock import patch
import consumer_galaga1310 as consumer
import test_lag1449 as bench
import time_lag1449 as timed
from prepare_lag1447 import DEST
from prepare_cart1449 import ARM, BASE, OUT
from stream_fps1417 import layout

ROOT=OUT.parent/'nes-window1450'/'lag'
MASKS=(0x18,0x18,0x18,0x18,0x1e,0x1e,0x18,0x18,0x1e,0x18)
FINE=(0,0,1,2,3,4,5,6,7,0)


def cases():
    # First four frames are the actual 1449 reentry test. Toggle the window
    # while keeping maps held on both banks; this exposes a stale first cell.
    frames=bench.reentry()
    assert all({(r>>36)&255 for r in frm[0][4]}=={0x18} for frm in frames)
    # Both window edges change together. The LAG receiver accepts these two masks.
    for mask,fine in zip(MASKS[4:],FINE[4:]):
        p,c,_=frames[3]
        s=p[:]
        s[4]=[(r&~((255<<36)|(7<<30)))|(mask<<36)|(fine<<30) for r in p[4]]
        frames.append((s,c,None))
    return frames


def capture(script):
    return script+"""
cb(w,0x2123,0x212f,function(a,v) event('win',a,v) end)
cb(w,0x2107,0x2107,function(a,v) event('page',a,v) end)
"""


def probe(arm):
    folder=ROOT/(arm.parent.name+'-'+arm.name+'-window')
    with patch.object(bench,'reentry',return_value=cases()):
        seq=timed.stream('reentry')
    consumer.run(arm,'debug',seq,layout(arm,'debug'),folder,0,
                 sink=DEST/'sink-program.hex',board=199,instrument=capture)
    regs={}
    apertures=[]
    for row in (folder/'events').read_text().splitlines():
        k,_,_,*fields=row.split()
        if k in ('win','page'):
            regs[int(fields[0])]=int(fields[1])
        if k=='final':
            g=int(fields[0])-1
            assert g==len(apertures)
            mask=MASKS[g]
            expected=(0 if mask&2 else 1)|(0 if mask&4 else 16)
            target={0x2107:0x51 if g&1 else 0x31,0x2123:2,0x2125:2,
                0x2126:0,0x2127:7,0x212a:0,0x212b:0,0x212c:17,
                0x212d:0,0x212e:expected,0x212f:0}
            assert all(regs[k]==v for k,v in target.items()),(g,mask,regs,target)
            apertures.append(dict(mask=mask,x=FINE[g],tmw=regs[0x212e],page=regs[0x2107]))
    assert len(apertures)==len(MASKS)
    return apertures


def test(arm,frames,mode):
    m=bench.Schedule(arm,mode,bench.cpu.layout(arm,mode))
    m.board=199
    m.guarded=False
    m.equivalent=True
    return bench.run(m,frames,9,68)


def run(arms):
    report={}
    reference=None
    frames=cases()
    for arm in arms:
        key=arm.parent.name+'-'+arm.name
        assert key not in report
        windows=probe(arm)
        debug=test(arm,frames,'debug')
        assert debug==test(arm,frames,'release')
        checked=(debug['outputs'],debug['pixels_cgram'])
        if reference is None:reference=checked
        assert reference==checked
        counts=[f['rows'] for f in debug['frames']]
        print(key,'PASS',counts,[x['tmw'] for x in windows])
        elf={mode:sha256((arm/mode/'link/src/obj-nes-100/sd2snes.elf').read_bytes()).hexdigest()
             for mode in ('debug','release')}
        report[key]=dict(windows=windows,rows=counts,pixels_cgram=checked[1],elf=elf)
    (ROOT/'windows.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    run([BASE,ARM,*map(Path,sys.argv[1:])])
