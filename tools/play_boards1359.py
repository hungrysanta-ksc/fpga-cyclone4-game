# SPDX-License-Identifier: MIT
"""Use original slots and post-start NMI samples for the four ROM shapes."""
from zlib import crc32
from functools import lru_cache
from prepare_boards1359 import OUT,PROBES,REPO,TREE,MODES
import prepare_cart1112 as dream
import play_boards1345 as old
from probe_exrom1086 import games
from play_cart1102 import capture
import probe_surom1085 as ref
import test_cart1112
import struct

CARTS={'ex5w':(0x90,20,20,1),'ex5h':(0x90,19,20,1),'dream':(0x90,19,20,0),
       'm5g':old.CARTS['ex5s'],'m5p':old.CARTS['m5z']}
GAMES={'knight2':('ex5w',0xc655f5be),'knight3':('ex5w',0x810987a4),
       'danpei2':('ex5h',0x6b370295),'dream':('dream',0x9f0e59b5),
       'castle':('m5g',old.GAMES['castle'][1]),'zrev':('m5p',old.GAMES['zrev'][1])}
SCENES={g if g!='zrev' else 'slot':g for g in GAMES}
FRAMES={'knight2':1500,'knight3':4140,'danpei2':1450}
REF=OUT/'reference'

@lru_cache(None)
def rom(game):
    p=games()[game] if game in FRAMES else dream.rom(game) if game=='dream' else old.rom(game)
    assert crc32(p.read_bytes())==GAMES[game][1]
    return p


def payload(key):
    if key in old.INPUT:return old.payload(key)
    if key=='dream':return (PROBES/'nes-cart1112/dream-gameplay.bin').read_bytes()
    history=(REF/(key+'.trace')).read_bytes().rsplit(b'HISTORY',1)[1].split(b'\x89PNG')[0]
    ram=bytearray(1024)
    mode=0
    for _,a,v in struct.iter_unpack('<HHB',history):
        if a==0x5104:mode=v&3
        if 0x5c00<=a<=0x5fff and mode!=3:ram[a-0x5c00]=v
    state=test_cart1112.scene(key,OUT=OUT,exram=ram)
    state[270:272]=bytes(2)
    return state


if __name__=='__main__':
    import sys
    ref.ROOT=OUT
    src='tests/nes-functional/play1102.lua'
    f=OUT/src
    REF.mkdir(exist_ok=True)
    f.parent.mkdir(exist_ok=True,parents=True)
    base=(REPO/src).read_text().replace('local m=emu.memType','''local m=emu.memType
local history={}
emu.addMemoryCallback(function(a,v)
 history[#history+1]=string.pack("<I2I2B",frame,a,v)
end,emu.callbackType.write,0x5000,0x5fff)''').replace(
        'out:write(png,table.concat(shots))','out:write("HISTORY",table.concat(history),png,table.concat(shots))')
    for key in sys.argv[1:] or FRAMES:
        f.write_text(base.replace(' local dq=@SU@',' if true then emu.setInput({a=frame%12<5,start=frame>180 and frame<700 and frame%97<5},0);return end\n local dq=@SU@'))
        capture(key,FRAMES[key],OUT=REF,rom=rom)
        data=(REF/(key+'.trace')).read_bytes()
        (OUT/(key+'.trace')).write_bytes(data.split(b'HISTORY')[0]+b'\x89PNG'+data.split(b'\x89PNG',1)[1])
        assert len(payload(key))==22280
