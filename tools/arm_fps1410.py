# SPDX-License-Identifier: MIT
"""Bind the 0x2236 input format to the fixed extended MMC5 board as well."""
from play_fps1410 import BASE,OUT,sys
from prepare_boards1311 import edit,shutil

def prepare(root):
    for mode in ('debug','release'):
        link=root/mode/'link'
        shutil.copytree(BASE/'arm01'/mode/'link',link)
        src=link/'src'
        edit(src/'nes_native165.c',('bool wide=nes_board_id==0xb7', 'bool wide=nes_board_id==0xbc || nes_board_id==0xb7'))
        if mode=='debug':
            for name in ('nes_checkpoint112.c','nes_budget210.c','nes_runtime_board165.inc'):
                f=src/name
                data=f.read_bytes()
                for key in (b'debug',b'DEBUG',b'edition=',b'buf[1]='):
                    data=data.replace(key+b'1409',key+b'1410')
                assert data!=f.read_bytes()
                f.write_bytes(data)
        for f in src.glob('nes_*.c'):f.touch()
if __name__=='__main__':prepare(OUT/sys.argv[1])
