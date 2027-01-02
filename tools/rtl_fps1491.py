# SPDX-License-Identifier: MIT
"""Collect real MN4 background changes at two NES frames per sample."""
from scene_fps1491 import OUT,CRC,rom
from test_cart1102 import run,seed
from rtl_fps1479 import cases,change
from scene_fps1490 import source
import rtl_fps1479 as sim
from shutil import copytree,copyfile
from unittest.mock import patch

def capture():
    d=OUT/'pins-mn4'
    key='mn4'
    copytree(source(key),d/key,dirs_exist_ok=True)
    copytree(source(key),OUT/'active'/key,dirs_exist_ok=True)
    def adapt(tb):
        cfg=".nrom(1'b0),.m4_small(1'b0),"
        tb=change(tb,'nes_rom_early service(','nes_rom_early service('+cfg)
        tb=change(tb,'nes_probe core(','nes_probe core('+cfg+".vertical(1'b0),.mt_small(1'b0),")
        return change(tb,'%d %h %h %h %h','%d %b %h %h %h')
    for i,n in enumerate(range(2758,2774,2)):
        name='s'+str(n)
        dest=d/f'idle{i}-pins.txt'
        if dest.exists():continue
        print('NMI',n,flush=True)
        (d/(name+'.trace')).write_bytes((OUT/(name+'.trace')).read_bytes()+(OUT/'s2760.png').read_bytes())
        state=seed(name,OUT=d)
        state[20]&=~8
        run('slot',OUT=d,GAMES={'slot':(key,CRC)},CARTS={key:cases[key][2]},
            seed=lambda _:state,rom=lambda _:rom(CRC),buttons=2 if n%10<4 else 0,record_trace=True,pins_only=True,adapt=adapt)
        copyfile(d/'slot-pins.txt',dest)
    with patch.object(sim,'OUT',OUT):sim.replay(key,8,'active')
if __name__=='__main__':capture()
