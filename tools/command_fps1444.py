# SPDX-License-Identifier: MIT
"""Capture a v1.25 command selection independently of the transition sample."""
from pathlib import Path
import sys,shutil
from unittest.mock import patch
from prepare_fps1443 import OUT as OLD
from boss_fps1442 import rtl,ref,ff,capture_pins
OUT=OLD.parent/'nes-window1444'

def reference(stamp):
    ref.ROOT=OUT
    src=(OLD.parent/'nes-window1442/tests/nes-functional/battle.lua').read_text()
    src=src.replace('frame>5 and frame%20<5','frame>5 and frame<150 and frame%20<5 or (frame>715 and frame<720) or (frame>800 and frame<805),b=(frame>900 and frame<905)')
    scripts=OUT/'tests/nes-functional'
    scripts.mkdir(exist_ok=True,parents=True)
    (scripts/'menu.lua').write_text(src)
    body=next((Path.home()/'Downloads').glob('7e762cf6*1b*.nsv')).read_bytes()[36:]
    d=ref.run_script('menu',ff,'menu',OUT,disable_db=True,HEX=body.hex(),FRAME=stamp,SU='false',HKROM='false',BLANK_NMI='false')
    state,h=d.split(b'HISTORY')
    events,png=h.split(b'\x89PNG',1)
    dest=OUT/f'ref/ff{stamp}'
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'state').write_bytes(state)
    (dest/'events').write_bytes(events)
    (OUT/f'menu{stamp}.png').write_bytes(b'\x89PNG'+png)

def collect(stamp):
    if not (OUT/'m5f').exists():shutil.copytree(OLD/'m5f/m5f',OUT/'m5f/m5f')
    with patch.object(rtl,'OUT',OUT),patch.dict(rtl.TRIAL,{'ff':'m5f'}),patch.object(rtl,'rom',lambda _:ff):
        with patch.object(rtl,'run',capture_pins):
            rtl.replay(f'ff:{stamp}:menu{stamp}')

if __name__=='__main__':
    (reference if 'ref' in sys.argv else collect)(int(sys.argv[1]))
