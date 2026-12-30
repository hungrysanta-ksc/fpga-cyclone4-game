# SPDX-License-Identifier: MIT
"""Replay captured PPU pins through the selected COOL image with Questa."""
import shutil
from prepare_fps1439 import ARM, OUT, PRIOR
from test_boards1338 import replay

ROOT=OUT/'capture'
PALACE=PRIOR/'palace'
SCENE='snap3360'


if __name__=='__main__':
    ROOT.mkdir(exist_ok=True)
    for name,src in [(SCENE,PALACE)]+[(f'ten{i:02d}',PRIOR/'capture') for i in range(8)]:
        pins=name+'-pins.txt'
        shutil.copyfile(src/pins,ROOT/pins)
        replay(name,ARM/'cool',ROOT)
        line=next(x for x in (ROOT/f'replay-1338-{name}-vsim.log').read_text().splitlines() if 'CAPTURE pins=' in x)
        print(name,line,flush=True)
        assert 'owned=1 valid=1 errors=0000000 patcherr=00 rows=224' in line
