# SPDX-License-Identifier: MIT
"""Collect Mapper 2/7 writes and physical PRG page samples, no game bytes exported."""
import json
from pathlib import Path
import struct
import tempfile
from prepare_boards1327 import OUT,REPO
from play_boards1327 import GAMES,rom,direct,ax,hero
import probe_surom1085 as ref


def controls(game):
    if game in ('rash','hera','dq2'):
        src=ax if game=='rash' else hero
        work=OUT/'streams'
        src.script(work,9999)
        lua=src.controls((work/'tests/nes-functional/play1102.lua').read_text(),game)
        return lua[lua.index('emu.addEventCallback(function()'):lua.index('local function dump')]
    lua=(REPO/'tests/nes-functional/play1102.lua').read_text()
    lua=lua[lua.index('emu.addEventCallback(function()'):lua.index('end,emu.eventType.inputPolled)')+len('end,emu.eventType.inputPolled)')]
    if game=='momo':
        lua=lua.replace('frame<740','frame<3700').replace('frame>760 and','frame>4000 and')
    return lua.replace('@SU@','false').replace('@HKROM@','false').replace('@ADVANCE@','0').replace('@PICK@','false').replace('@WORLD1@','false')


def collect(game, *, get_rom=rom, direct_mode=direct):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua='local out=assert(io.open(@OUT@,"wb"))\nlocal frame=0\n'+controls(game)+"""
local m=emu.memType.nesMemory
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2I2BB',frame,a,v,emu.read(a,m)))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 out:write(string.pack('<I2I2BB',frame,0,emu.convertAddress(0x8000,m).address>>14,emu.convertAddress(0xc000,m).address>>14))
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1327.lua').write_text(lua)
    ref.ROOT=root
    raw=get_rom(game).read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        copy=Path(folder)/'latch.nes'
        copy.write_bytes(raw)
        events=ref.run_script(game,copy,'trace1327',root,disable_db=(game!='argos'))
    is_ax=game=='rash'
    plain=direct_mode(game)
    mask=raw[4]-1
    assert mask in (15,31) and (not is_ax or mask==15)
    frames=writes=page=screen=flips=0
    low,high=0,1 if is_ax else mask
    pages=set()
    with (root/(game+'.txt')).open('w') as fp:
        for frame,addr,value,bus in struct.iter_unpack('<HHBB',events):
            assert frame==frames
            if addr:
                offset=(high if addr>=0xc000 else low)*16384+(addr&16383)
                assert addr>=32768 and bus==raw[16+offset],(frame,addr,bus,raw[16+offset])
                page=value if plain else value&bus
                low,high=((page&7)*2,(page&7)*2+1) if is_ax else (page&mask,mask)
                flips+=is_ax and screen!=page>>4&1
                screen=page>>4&1 if is_ax else 0
                pages.add(low)
                writes+=1
            else:
                assert (value,bus)==(low,high),(frame,low,high,value,bus)
                frames+=1
            fp.write(f'{addr} {value} {bus} {low} {high} {screen}\n')
    assert frames==7212 and writes
    return dict(frames=frames,writes=writes,low_pages=sorted(pages),single_screen_changes=flips,direct=bool(plain))


if __name__=='__main__':
    result={}
    for game in GAMES:
        result[game]=collect(game)
        print(game,result[game],flush=True)
    (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
