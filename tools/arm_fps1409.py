# SPDX-License-Identifier: MIT
"""Keep 1408 loader behavior on ARM. Only the debug label changes."""
from board_fps1409 import OUT,BASE,sys,shutil

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/'arm03'/mode/'link',link)
        if mode=='debug':
            src=link/'src'
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=src/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1408',key+b'1409')
                assert data!=f.read_bytes()
                f.write_bytes(data)
            for f in src.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
