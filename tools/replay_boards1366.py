# SPDX-License-Identifier: MIT
"""Identical Galaga fixture on archived, linked debug builds. No time model."""
from audit_boards1366 import PROBES,REPORT,sha
from stage_nes_slots1310 import link
from perf_boards1365 import Machine,palette,counts,pictures
from zipfile import ZipFile
import json

def audit():
    data=[row for row in pictures() if 960<=row[0]<1080]
    # pictures() omits two blank-mask transitions that end-of-frame inputs cannot reproduce.
    assert [r[0] for r in data]==[i for i in range(960,1080) if i not in (1001,1002)]
    sample={}
    for n in (1310,1322,1330,1340,1345,1350,1357,1362,1364,1365):
        root=PROBES/f'nes-window{n}'
        record=json.loads((REPORT/('nes-window1310.json' if n==1310 else f'nes-boards{n}.json')).read_bytes())
        arm=link(record['trial']) if n==1310 else root/record['arm_trial']
        src=arm/'debug/link/src'
        meta=record['archives']['debug']
        archive=root/'handoff'/meta['zip']
        assert sha(archive.read_bytes())==meta['sha256']
        with ZipFile(archive) as z:
            assert z.read('sd2snes/firmware.stm')==(src/'obj-nes-100/firmware.stm').read_bytes()
            boards=[p for p in z.namelist() if p.startswith('sd2snes/nes-') and p.endswith('.bi3')]
            board=sha(z.read('sd2snes/nes-'+('mn4' if n==1365 else 'nr0')+'.bi3'))
        a=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
        modes=[counts(arm,'debug',data[phase::2],a) for phase in (0,1)]
        if sample:assert modes==sample[1310]['phases'],n
        sample[n]=dict(images=len(boards),galaga_image=board,archive=meta['sha256'],phases=modes)
        print(n,len(boards),board[:9],[v['spi'][:10] for v in modes],flush=True)
    return sample
if __name__=='__main__':
    sample=audit()
    (REPORT/'nes-replay1366.json').write_bytes((json.dumps(sample,indent=2)+'\n').encode())
