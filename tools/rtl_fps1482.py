# SPDX-License-Identifier: MIT
from scene_fps1482 import OUT,CRC,rom
from test_cart1102 import run,seed
from rtl_fps1479 import cases,change
import rtl_fps1479 as sim
from shutil import copytree,copyfile
from unittest.mock import patch
import sys
def capture(n):
    d=OUT/f'rtl{n}'
    key='m36'
    k=f's{n}'
    copytree(OUT.parent/'nes-window1479/shared/m36',d/key,dirs_exist_ok=True)
    png=(OUT/'s30.png').read_bytes()
    (d/(k+'.trace')).write_bytes((OUT/(k+'.trace')).read_bytes()+png)
    if int((d/(k+'.trace')).read_bytes().split(b'\n',1)[0].split()[8])==0:
        # A few NMI checkpoints have PPUMASK off on entry. Use the
        # existing MMC3 blank-screen fixture branch, preserving mask 0.
        copyfile(d/(k+'.trace'),d/'wood.trace')
        k='wood'
    state=seed(k,OUT=d)
    state[20]&=~8
    def adapt(tb):
        cfg=".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),"
        tb=change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
        tb=change(tb,'nes_probe core(','nes_probe core('+cfg)
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    if not (d/'slot-pins.txt').exists():
        run('slot',OUT=d,GAMES={'slot':(key,CRC)},CARTS={key:cases[key][2]},
            seed=lambda _:state,rom=lambda _:rom(CRC),buttons=0,record_trace=True,pins_only=True,adapt=adapt)
    (d/'pins-m36').mkdir(exist_ok=True)
    copyfile(d/'slot-pins.txt',d/'pins-m36/idle0-pins.txt')
    copytree(d/key,d/'release/m36',dirs_exist_ok=True)
    with patch.object(sim,'OUT',d):sim.replay(key,1,'release')
if __name__=='__main__':
    for x in sys.argv[1:]:
        print(x,flush=True)
        capture(int(x))
