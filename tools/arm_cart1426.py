# SPDX-License-Identifier: MIT
"""Allow the checked overflow retry on wide MMC3 before any tile or map leaves."""
import shutil
from arm_cart1425 import ARM as BASE
from board_cart1426 import OUT

ARM = OUT/'arm03'


def stage():
    for mode in ('debug', 'release'):
        dst = ARM/mode/'link'
        shutil.copytree(BASE/mode/'link',dst)
        if mode=='debug':
            for name,n in [('nes_runtime_board165.inc',1),('nes_budget210.c',1),('nes_checkpoint112.c',2)]:
                f=dst/'src'/name
                data=f.read_bytes()
                old = b'=1425;' if n==1 else b'1425'
                assert data.count(old)==n
                f.write_bytes(data.replace(old,old.replace(b'1425',b'1426')))
        # The collector accepts 32 maps. OBJ-only bands reserve one of
        # the 32 SNES rows for transparent BG. On overflow, reuse only
        # fully identical maps without any exceptional plane, as for 1158.
        f=dst/'src/nes_planner211.c'
        data=f.read_bytes()
        old=b'(nes_board_id!=0xb7 &&'
        assert data.count(old)==1
        f.write_bytes(data.replace(old,b'(nes_board_id!=0x7c && nes_board_id!=0xb7 &&'))
        for c in (dst/'src').glob('nes_*.c'):
            c.touch()


if __name__=='__main__':
    stage()
