# SPDX-License-Identifier: MIT
"""Recreate a field and SELECT screen using the standard game-start controls."""
from prepare_boards1361 import *
from play_boards1356 import ALL as STANDARD,CARTS as STD,rom as old_rom
from prepare_cart1107 import GAMES,CARTS as HK,rom as star_rom
from play_cart1102 import capture
import probe_surom1085 as runner
from tempfile import TemporaryDirectory
from pathlib import Path
ALL={**STANDARD,**GAMES}
CARTS={**STD,**HK}
def rom(k):
    return star_rom(k) if k=='star' else old_rom(k)

def reference(key,n,controls):
    target=OUT/key
    target.mkdir(exist_ok=True)
    f=Path('tests/nes-functional/play1102.lua')
    script=f.read_text().replace('if @HKROM@ then\n  local function press','if @HKROM@ then\n  if frame>=2300 then emu.setInput({'+controls+'},0);return end\n  local function press')
    with TemporaryDirectory() as t:
        dst=Path(t)/f
        dst.parent.mkdir(parents=True)
        dst.write_text(script)
        old=runner.ROOT
        try:
            runner.ROOT=Path(t)
            capture('star',n,OUT=target,rom=star_rom)
        finally: runner.ROOT=old

WALK=(
    'down=frame>=2400 and frame<2440 or frame>=3400 and frame<3500 or frame>=3600 and frame<3650,'
    'right=frame>=3020 and frame<3035 or frame>=3160 and frame<3178,'
    'up=frame>=2700 and frame<2780 or frame>=2940 and frame<3020 or frame>=3035 and frame<3160 or frame>=3180 and frame<3300 or frame>=4030 and frame<4065,'
    'left=frame<2400 or frame>=2440 and frame<2700 or frame>=2780 and frame<2940 or frame>=3300 and frame<3400 or frame>=3500 and frame<3600 or frame>=3660 and frame<3700 or frame>=4010 and frame<4018,'
    'a=frame>=4080 and frame<4085'
)

def following():
    for key,n,cmd in [('star',2390,'select=frame>=2310 and frame<2314'),('field',2300,''),('npc',4220,WALK)]:
        reference(key+'next',n+1,cmd)

if __name__=='__main__':
    reference('field',2300,'')
    reference('star',2390,'select=frame>=2310 and frame<2314')
    reference('npc',4220,WALK)
    following()
