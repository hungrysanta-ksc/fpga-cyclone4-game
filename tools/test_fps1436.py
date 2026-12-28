# SPDX-License-Identifier: MIT
"""Replay vertical motion, the changing axis and a continued pan with both bank phases."""
from concurrent.futures import ProcessPoolExecutor
import json
from functools import lru_cache
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import shutil

from prepare_fps1436 import ARM, MODES, IDS
from rom_fps1436 import OUT, IMAGES, PRIOR, RTL
from package_boards1311 import sha
import image_nes_slots1300 as pgm
import replay_fps1432 as replay
from ring_fps1430 import WIDE, video
from scroll_fps1433 import fixture
from replay_fps1432 import play, Trial, layout

if '1437' in sys.argv:
    from prepare_fps1437 import ARM, IDS, OUT
    assert sys.argv[1] in ('turn','pairs','small')
replay.DIRECT_COLUMNS=IDS


@lru_cache(None)
def frames():
    return fixture()['left'][:5] if 'small' in sys.argv else fixture()['turn'][18:]


def run(job):
    mode,board=job
    m=Trial(ARM,mode,layout(ARM,mode))
    result=[]
    for phase in ((0,) if 'small' in sys.argv else (0,1)):
        scene=frames()[phase:12]
        blocks=video.blocks
        def encode(data,generation):
            if board not in WIDE:
                return blocks(data,generation=generation)
            cells=[(cell&16383)|((cell>>14)<<16) for cell in data[0]]
            return blocks([cells,*data[1:]],wide=True,generation=generation)
        with patch.object(video,'blocks',encode):
            try:
                r=play(m,board,scene,mark_unchanged=board in (0x84,0xb5))
            except AssertionError as err:
                raise AssertionError((mode,hex(board),phase,str(err))) from err
        strips=[i+phase for i,row in enumerate(r['trace']) if row[2]]
        if 'small' in sys.argv:
            assert strips==[2,3],(mode,hex(board),r['trace'])
            assert all(r['trace'][i][0]==91 for i in strips)
            assert m.peer.sent==m.peer.retired
            result.append(dict(pixels=r['pixels_sha256'],strips=strips))
            continue
        assert strips==[6,7],(mode,hex(board),phase,r['trace'])
        assert [r['trace'][i-phase][0] for i in (6,7)]==[91,91]
        assert all(r['trace'][i-phase][0]>1700 for i in (9,10))
        assert m.peer.sent==m.peer.retired
        result.append(dict(phase=phase,pixels=r['pixels_sha256'],
                           map_bytes=[row[0] for row in r['trace']]))
    return result


def programmer():
    for tree in [*IMAGES,'m5u']:
        folder=OUT/tree if tree!='m5u' else RTL
        with TemporaryDirectory(prefix='nes1436-') as tmp, patch.object(pgm,'LINK',ARM), patch.object(sys,'argv',[]):
            q=Path(tmp)
            shutil.copyfile(folder/f'nes-{tree}.bi3',q/'nes-m4b.bi3')
            shutil.copyfile(folder/('route' if tree!='m5u' else 'fit')/'board.rbf',q/'board.rbf')
            pgm.check(q)
            report=json.loads((q/'programmer/result.json').read_bytes())
            assert report['passed'] and report['image_sha256']==sha((q/'nes-m4b.bi3').read_bytes())
            assert report['rbf_sha256']==sha((q/'board.rbf').read_bytes())
            (OUT/f'loader-{tree}.json').write_bytes(json.dumps(report,indent=2).encode())


if __name__=='__main__':
    if sys.argv[1]=='turn':
        from turn_fps1435 import test
        runs=[test(m,b,ARM,'1437' if '1437' in sys.argv else '1436') for m in MODES for b in (0x84,0xb5)]
        assert all(v==runs[0] for v in runs)
        (OUT/'turn.json').write_bytes(json.dumps(runs[0],indent=2).encode())
    elif sys.argv[1]=='loader':
        programmer()
    else:
        jobs=[(mode,b) for mode in MODES for b in IDS]
        with ProcessPoolExecutor(4) as pool:
            tests=dict(zip(jobs,pool.map(run,jobs),strict=True))
        for b in IDS:
            assert tests['debug',b]==tests['release',b]
            for i in range(len(tests['debug',b])):
                assert tests['debug',b][i]['pixels']==tests['debug',0x84][i]['pixels']
        (OUT/('small.json' if 'small' in sys.argv else 'pairs.json')).write_bytes(json.dumps({f'{b:02x}':tests['debug',b] for b in IDS},indent=2).encode())
        print('PASS',sys.argv[1],len(IDS))
