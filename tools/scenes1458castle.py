# SPDX-License-Identifier: MIT
"""Observe the supplied Castlevania III slot in Mesen and restore it on the X5U core."""
import json,shutil,struct,sys,zlib
from unittest.mock import patch
import probe_surom1085 as ref
import verify_boards1360 as verify
from test_boards1360 import adapt
from play_boards1359 import CARTS,rom
from test_cart1102 import run
from scenes1458 import D,OUT,P

GAME=D/"Castlevania III - Dracula's Curse (U) [!].nes"

def load():
    assert GAME.read_bytes()==rom('castle').read_bytes()
    data=(D/'7cc9c669-60000-1b-Castlevani (1).nsv').read_bytes()
    assert struct.unpack('<9I',data[:36])==(0x5353454e,1,zlib.crc32(GAME.read_bytes()),393216,1,22280,8,zlib.crc32(data[36:]),zlib.crc32(data[:32]))
    return data[36:]

def observe():
    src=(ref.ROOT/'tests/nes-functional/castle1114.lua').read_text().replace('field==160','field==8')
    # The restore is armed at endFrame. Field zero precedes the first
    # complete reference picture, keep field one with all eight traces.
    src=src.replace('local snaps={}', 'local snaps={}\nlocal first')
    src=src.replace(' if (a&7)==0 then',r""" if field>=0 and (a&7)~=7 then
     local st=emu.getState()
     local y=st['ppu.scanline']
     if y>=0 and y<240 then log:write(field,' ',y,' ',st['ppu.cycle'],' ',a&7,' ',v,'\n') end
     end
     if (a&7)==0 then""").replace("log:write(string.pack('<I4I4I4I4I4',field,count,hash,#snap,#png),snap,png)",
        'if field==1 then first=png elseif field==7 then log:write(first) end')
    f=OUT/'tests/nes-functional/latest.lua'
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_text(src)
    with patch.object(ref,'ROOT',OUT):
        raw=ref.run_script('latestpc',GAME,'latest',OUT,SLOT=json.dumps(load().hex()),UP='false')
    cutoff=raw.index(b'\x89PNG')
    (OUT/'latest.png').write_bytes(raw[cutoff:])
    print(raw[:cutoff].decode(),flush=True)

def restore():
    slot=load()
    src=P/'nes-window1360/trial01/fit/inputs'
    shutil.copytree(src,OUT/'x5u',dirs_exist_ok=True)
    if not (OUT/'latest-pins.txt').exists():
        run('latest',OUT=OUT,GAMES={'latest':('x5u',0x7cc9c669)}, CARTS={'x5u':CARTS['m5g']},
            seed=lambda _:slot,rom=lambda _:GAME,buttons=0,adapt=adapt,exrom=True,pins_only=True,record_trace=True)
    (OUT/'base').mkdir(exist_ok=True)
    shutil.copyfile(OUT/'latest-pins.txt',OUT/'base/latest-pins.txt')
    with patch.object(verify,'T',OUT):verify.capture(OUT,'latest')

if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    if '--rtl' in sys.argv:restore()
    else:observe()
