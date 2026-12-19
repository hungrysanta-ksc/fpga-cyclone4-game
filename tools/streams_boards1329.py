# SPDX-License-Identifier: MIT
"""Sample MMC1 PRG and CHR mappings at frame end. Preserve write adjacency."""
import json
import struct
import sys
from unittest.mock import patch
from play_boards1329 import OUT,REPO,GAMES,rom,dream,yoshi,ref


def controls(game,root):
    if game=='dream':
        dream.script(root,frame=9999)
        lua=(root/'tests/nes-functional/play1102.lua').read_text()
    else:
        lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
        if game=='yoshi':
            lua=yoshi.controls(lua,game)
        if game=='tsubasa':
            lua=lua.replace(' local dq=@SU@',''' if frame>=310 then
    emu.setInput({down=frame%140<6 or frame%140>=16 and frame%140<22,
        a=frame%140>=36 and frame%140<42, start=frame%180<5},0)
    return
 end
 local dq=@SU@''')
    return lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]


def collect(game):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua='local out=assert(io.open(@OUT@,"wb"))\nlocal frame=0\n'+controls(game,root)+"""
local m=emu.memType
local last=-10
emu.addMemoryCallback(function(a,v)
 local cycle=assert(emu.getState()['cpu.cycleCount'])
 out:write(string.pack('<I2BBBB',a,v,cycle==last+1 and 1 or 0,0,0))
 last=cycle
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 local function p(a) return emu.convertAddress(a,m.nesMemory).address>>14 end
 local function c(a) return emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes).address>>12 end
 out:write(string.pack('<I2BBBB',0,p(0x8000),p(0xc000),c(0),c(4096)))
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1329.lua').write_text(lua)
    with patch.object(ref,'ROOT',root):
        events=ref.run_script(game,rom(game),'trace1329',root,SU='true',HKROM='false',
                              WORLD1='false',PICK='false',ADVANCE=0)
    frames=writes=adjacent=0
    prg,chr_pages=set(),set()
    with (root/(game+'.txt')).open('w') as fp:
        for addr,a,b,c,d in struct.iter_unpack('<HBBBB',events):
            if addr:
                assert addr>=32768 and b<=1
                writes+=1
                adjacent+=b
            else:
                frames+=1
                prg.update([a,b])
                chr_pages.update([c,d])
            fp.write(f'{addr} {a} {b} {c} {d}\n')
    assert frames==7212 and writes and max(prg)<8 and max(chr_pages)<(8 if game=='yoshi' else 32)
    return dict(frames=frames,writes=writes,adjacent=adjacent,prg16=sorted(prg),chr4=sorted(chr_pages))


if __name__=='__main__':
    result={}
    for game in sys.argv[1:] or GAMES:
        result[game]=collect(game)
        print(game,result[game],flush=True)
    (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
