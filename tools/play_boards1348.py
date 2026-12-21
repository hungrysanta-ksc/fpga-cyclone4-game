# SPDX-License-Identifier: MIT
"""Use the same post-start scenes as 1317, plus a mapper 192 dialogue."""
from pathlib import Path
from unittest.mock import patch
from zlib import crc32
import sys
import shutil
import play_cart1117 as old
import probe_surom1085 as ref
from prepare_boards1348 import OUT,PROBES,M192,M195
from test_cart1102 import seed

GAMES={**old.GAMES,'metal':('192',0x5bf40aac)}
CARTS={**old.CARTS,'192':(0x88,19,18,0)}
ORIGINAL={k:M192 if k=='metal' else M195 for k in GAMES}
SCENES={k:k for k in GAMES}
FRAMES={**old.FRAMES,'metal':3200}
CAP=OUT/'captures'


def rom(key):
    if key!='metal':return old.rom(key)
    return next(f for f in (Path.home()/'Downloads/test').glob('*.nes') if crc32(f.read_bytes())==GAMES[key][1])


def scene(key):
    state=seed(key,OUT=CAP)
    assert state[41]&0x20 and state[40]&16
    state[20]&=~8
    del state[4880:8976]
    state[4:8]=(4292).to_bytes(4,'little')
    return state


def metal(frame,path=CAP):
    lua=(ref.ROOT/'tests/nes-functional/play1102.lua').read_text()
    lua=lua.replace(' local dq=@SU@',''' if frame>0 then
  emu.setInput({start=(frame<2000 and frame%101<5) or (frame>=2430 and frame<2440),right=frame>=1860 and frame<1950 and frame%30<5,a=(frame<1800 or (frame>=1980 and frame<=2400) or frame>2490) and frame%41<5},0)
  return
 end
 local dq=@SU@''')
    script=path/'tests/nes-functional/play1102.lua'
    script.parent.mkdir(parents=True,exist_ok=True)
    script.write_text(lua)
    with patch.object(ref,'ROOT',path):old.capture('metal',frame,OUT=path,rom=rom,disable_db=True)


if __name__=='__main__':
    for key in sys.argv[1:] or GAMES:
        if key=='metal':
            metal(FRAMES[key])
            metal(FRAMES[key]+1,CAP/'following')
        else:
            # Freeze the legacy run including uninitialised WRAM and both NMIs.
            for sub in ('','following'):
                target=CAP/sub
                target.mkdir(parents=True,exist_ok=True)
                for suffix in ('.trace','-raw.trace','.png'):
                    name=key+suffix
                    shutil.copyfile(PROBES/'nes-window1317/captures'/sub/name,target/name)
