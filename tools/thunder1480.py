# SPDX-License-Identifier: MIT
"""GxROM uses the existing CS1 latch and non-battery checkpoint lane."""
from board_fps1480 import OUT
from pathlib import Path
from unittest.mock import patch
import probe_surom1085 as host,play_cart1102 as play,test_cart1102 as hw
from targets_cart1457 import route,Machine,classify,fat16
from check_surom1085 import state
from zlib import crc32
from shutil import copytree
import sys,struct
ROM=Path.home()/'Documents/ROMS/NES/Thunder & Lightning (U).nes'
raw=ROM.read_bytes()
assert len(raw)==0x28010 and crc32(raw[16:])==0x7a10d10d
root=OUT/'gx'
root.mkdir(exist_ok=True)

def pc():
    p=root/'tests/nes-functional'
    p.mkdir(exist_ok=True,parents=True)
    lua=(host.ROOT/'tests/nes-functional/play1102.lua').read_text()
    lua=lua.replace(' local s=emu.getState()',""" bank=(emu.convertAddress(0x8000,m.nesMemory,emu.cpuType.nes).address>>15) |
         ((emu.convertAddress(0,m.nesPpuMemory,emu.cpuType.nes).address>>13)<<2)
 local s=emu.getState()""")
    (p/'play1102.lua').write_bytes(lua.encode())
    with patch.object(host,'ROOT',root):
        play.capture('thunder',1350,OUT=root,rom=lambda _:ROM,disable_db=True)

def seed(key):
    data=hw.seed(key,OUT=root)
    bank=int((root/'thunder.trace').read_bytes().split(b'\n',1)[0].split()[14])
    assert 0<=bank<16
    struct.pack_into('<QQQ',data,33*8,bank,0,0)
    data[20]&=~8
    return data

def rtl():
    def adapt(tb):
        return tb.replace('nes_probe core(',"nes_probe core(.cd_small(1'b1),.nr_config(5'b10110),").replace('nes_rom_early service(',"nes_rom_early service(.wide_chr(1'b1),.cd(1'b1),")
    copytree(OUT/'active/cs1',root/'cs1',dirs_exist_ok=True)
    hw.run('thunder',OUT=root,GAMES={'thunder':('cs1',0x7a10d10d)},CARTS={'cs1':(175,17,15,1)},seed=seed,rom=lambda _:ROM,adapt=adapt,buttons=0x81)

def arm(trial):
    import check_fps1408 as linked
    for mode in ['release','debug']:
        src=OUT/trial/mode/'link/src'
        assert route(src,raw)==(175,'cs1')
        m=Machine(src,fat16())
        for i,bit in [(6,1),(6,2),(6,8),(7,16),(8,1)]:
            h=bytearray(raw[:16]);h[i]^=bit
            assert classify(m,bytes(h),len(raw))!=175
        assert classify(m,raw[:16],len(raw)-1)!=175
        assert state(175,0x7a10d10d,len(raw)-16,21264,root=OUT/trial,mode=mode,has_battery=False,gameplay=seed('thunder'),header_battery=False,check_lengths=True)==seed('thunder')
        print(mode,'GX menu/slot',flush=True)
    with patch.multiple(linked,GAMES={'thunder':(175,'cs1',2658)},rom=lambda _:ROM):
        linked.check(OUT/trial,'thunder',trace=True)

if __name__=='__main__':
    if sys.argv[1]=='pc':pc()
    elif sys.argv[1]=='rtl':rtl()
    else:arm(sys.argv[1])
