# SPDX-License-Identifier: MIT
"""Freeze the 1299 candidate and give the diagnostic files a distinct edition."""
from unittest.mock import patch
import sys
import board_nes_slots1294 as board
import stage_nes_slots1299 as arm
import receiver_nes_slots1299 as cpu

ROOT = arm.ROOT.with_name('nes-window1300')
FINAL = ROOT/'final'
LINK = FINAL/'sense'/arm.SUB


def stage(mode):
    with patch.object(arm, 'ROOT', FINAL):
        arm.make('sense', mode)
    src = LINK/mode/'link/src'
    if mode == 'debug':
        count = 0
        for path in [*src.glob('nes_*.c'), src/'nes_runtime_board165.inc']:
            data = updated = path.read_bytes()
            for prefix in (b'debug', b'DEBUG', b'edition=', b'buf[1]='):
                count += data.count(prefix+b'1279')
                updated = updated.replace(prefix+b'1279', prefix+b'1300')
            if data != updated:
                path.write_bytes(updated)
        assert count == 7, count
        # Post-run only. Publish the existing 12 five-second bins on M4B.
        f = src/'nes_runtime_board165.inc'
        f.write_text(board.once(f.read_text(), 'if(nes_board_id==0xb7){',
                                'if(nes_board_id==0x95){'))


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True)
    if sys.argv[1:] == ['fit']:
        board.STRIDE = arm.ROOT/'column'
        sys.exit(board.build(ROOT/'fit01', board.warm))
    elif sys.argv[1:] == ['gameplay']:
        import shutil
        from replay_nes_hybrid1275 import replay
        root = ROOT/'gameplay'
        shutil.copytree(ROOT/'fit01/inputs', root/'m4b')
        shutil.copyfile(board.OUT/'game02/1440/smb3.trace', root/'smb3.trace')
        replay(root, 1440)
    elif sys.argv[1:] == ['receiver']:
        FINAL.mkdir(exist_ok=True)
        with patch.object(cpu, 'ROOT', FINAL):
            cpu.make('column')
        assert (FINAL/'column/sink-program.hex').read_bytes() == (arm.ROOT/'column/sink-program.hex').read_bytes()
    else:
        assert sys.argv[1] == 'sense'
        stage(sys.argv[2])
