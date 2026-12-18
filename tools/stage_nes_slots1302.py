# SPDX-License-Identifier: MIT
"""Record the 1301 post-run profile for NROM. No in-game changes."""
from unittest.mock import patch
import sys
import stage_nes_slots1301 as previous

ROOT = previous.ROOT.with_name('nes-window1302')
FINAL = ROOT/'final'
LINK = FINAL/'sense'/previous.prev.arm.SUB


def stage(mode):
    with patch.object(previous,'FINAL',FINAL), patch.object(previous,'LINK',LINK):
        previous.stage(mode)
    if mode == 'release':
        return
    src = LINK/mode/'link/src'
    count = 0
    for f in [*src.glob('nes_*.c'),src/'nes_runtime_board165.inc']:
        original = data = f.read_bytes()
        for prefix in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
            count += data.count(prefix+b'1301')
            data = data.replace(prefix+b'1301',prefix+b'1302')
        if f.name == 'nes_runtime_board165.inc':
            guard = b'if(nes_board_id==0x95){'
            assert data.count(guard) == 1
            data = data.replace(guard,b'if(nes_board_id==0xa7){')
        if original != data:
            f.write_bytes(data)
    assert count == 7


if __name__=='__main__':
    assert sys.argv[1]=='sense' and sys.argv[2] in ('debug','release')
    stage(sys.argv[2])
