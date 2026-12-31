# SPDX-License-Identifier: MIT
"""Run both collectors with the very same PPU pins. Include post-NMI CHR."""
from rtl_cart1466 import *
import traceback
import rows_cart1466 as rows
import test_boards1338 as games
import test_fps1440 as test

def run(key,n,new):
    tmp=OUT/('fixed' if new else 'control')/key
    tmp.mkdir(parents=True,exist_ok=True)
    name=f'p{n}'
    src=OUT/key
    if key=='old':
        shutil.copyfile(src/str(n)/'live/dqk-pins.txt',tmp/(name+'-pins.txt'))
        games.replay(name,OUT/'m5u/board',tmp)
        return
    shutil.copyfile(src/(name+'-pins.txt'),tmp/(name+'-pins.txt'))
    with patch.multiple(test,ROOT=tmp,source=lambda _: (tmp,rows.pattern(key,n)),ARM=tmp.parent,
                        RAM=test.RAM.replace('wire blank;', 'wire [8:0] blank;')):
        test.replay(name)
if __name__=='__main__':
    failed=[]
    for new in (True,False):
        dest=OUT/('fixed' if new else 'control')
        shutil.copytree((OUT if new else BASE)/'cool/board',dest/'cool',dirs_exist_ok=True)
        for key in ('attack','old','end'):
            numbers=FRAMES[key]
            if not new and key=='old':continue
            for n in numbers:
                if not new:
                    # Retain an existing control only for byte-identical CHR.
                    src=OUT/key
                    raw=(src/f'p{n}.trace').read_bytes().split(b'\n',1)[1]
                    if rows.pattern(key,n)==raw[12588:12588+65536]:
                        (dest/key).mkdir(exist_ok=True)
                        for filename in (f'p{n}-pins.txt',f'replay-1338-p{n}-vsim.log'):
                            shutil.copyfile(src/filename,dest/key/filename)
                        continue
                print(key,n,new,flush=True)
                try:run(key,n,new)
                except AssertionError:
                    if new:failed.append((key,n));traceback.print_exc();continue
                    print('control failed capture',key,n,flush=True)

    games.spi.run('mask1466',OUT/'cool/board','mask1466',(games.spi.TESTS/'mask1466.sv').read_text(),'nes_tile205',OUT=OUT)
    print("PASS masked BG",flush=True)

    assert not failed,failed
