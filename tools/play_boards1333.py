# SPDX-License-Identifier: MIT
"""Sample FME-7 PRG and CHR mappings at frame end. Replay all writes in order."""
import json
import struct
import sys
from unittest.mock import patch
from prepare_boards1311 import PROBES,REPO
from prepare_cart1124 import rom as bat_rom
from play_fme1103 import rom as danpei_rom
import probe_surom1085 as ref


OUT=PROBES/'nes-window1333'
CAP=OUT/'captures'
CARTS={'fm1':(0xa6,17,17,0),'fme':(0x93,17,18,0)}
GAMES={'bat':('fm1',0x15f9a645),'danpei':('fme',0x4f565c1e)}
SAVE={'bat':1600,'danpei':2700}
SCENES={g+str(n):g for g,n in SAVE.items()}|{'danpei2250':'danpei'}


def rom(game):
    return bat_rom(game) if game=='bat' else danpei_rom()


def controls(game):
    if game=='bat':
        return """ emu.setInput({start=frame>60 and frame<950 and frame%101<5,
   right=frame>950 and frame%140<80,a=frame>950 and frame%73<18,b=frame>950 and frame%17<5},0)
"""
    lua=(REPO/'tests/nes-functional/fme1103.lua').read_text()
    return lua[lua.index(' emu.setInput'):lua.index('end,emu.eventType.inputPolled)')]


def capture(game,frame):
    lua=(REPO/'tests/nes-functional/fme1103.lua').read_text()
    lua=lua.replace(controls('danpei'),controls(game))
    key=game+str(frame)
    for n,root in enumerate((CAP,CAP/'following')):
        work=root/'tests/nes-functional'
        work.mkdir(parents=True,exist_ok=True)
        (work/'scene1333.lua').write_text(lua)
        with patch.object(ref,'ROOT',root):
            data=ref.run_script(key,rom(game),'scene1333',root,disable_db=True,FRAME=frame+n)
        print(key,data.split(b'\n')[0][:140],flush=True)
        sig=b'\x89PNG\r\n\x1a\n'
        (root/(key+'.png')).write_bytes(sig+data.split(sig)[1])


def collect(game):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    lua="""local out=assert(io.open(@OUT@,"wb"))
local frame=0
local m=emu.memType
emu.addEventCallback(function()
@CONTROLS@
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2B',a,v))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 local row=string.pack('<I2',0)
 for i=0,11 do
  local a
  if i<4 then a=emu.convertAddress(0x8000+i*8192,m.nesMemory)
  else a=emu.convertAddress((i-4)*1024,m.nesPpuMemory,emu.cpuType.nes) end
  row=row..string.pack('<I2',a and a.address and a.address>=0 and (a.address>>(i<4 and 13 or 10)) or 65535)
 end
 out:write(row)
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1333.lua').write_text(lua.replace('@CONTROLS@',controls(game)))
    with patch.object(ref,'ROOT',root):
        events=ref.run_script(game,rom(game),'trace1333',root,disable_db=True)
    frames=writes=i=0
    prg,chr_pages=set(),set()
    with (root/(game+'.txt')).open('w') as fp:
        while i<len(events):
            addr,=struct.unpack_from('<H',events,i)
            i+=2
            if addr:
                assert addr>=32768
                writes+=1
                print(addr,events[i],file=fp)
                i+=1
            else:
                frames+=1
                banks=struct.unpack_from('<12H',events,i)
                # Only startup before the game assigns the switchable banks.
                assert [i for i,b in enumerate(banks) if b==65535]==(
                    [0,1,2,*range(4,12)] if frames<=2 else list(range(4,12)) if frames==3 else [])
                prg.update(set(banks[:4])-{65535})
                chr_pages.update(set(banks[4:])-{65535})
                print(0,*banks,file=fp)
                i+=24
    _,p,c,_=CARTS[GAMES[game][0]]
    assert i==len(events) and frames==7212 and writes and max(prg)<(1<<(p-13)) and max(chr_pages)<(1<<(c-10))
    return dict(frames=frames,writes=writes,prg8=sorted(prg),chr1=sorted(chr_pages))


if __name__=='__main__':
    for key,game in SCENES.items():
        if not sys.argv[1:] or game in sys.argv[1:] or key in sys.argv[1:]:
            capture(game,int(key[len(game):]))
    if sys.argv[1:] and all(key in SCENES for key in sys.argv[1:]):sys.exit(0)
    result={}
    for game in sys.argv[1:] or GAMES:
        result[game]=collect(game)
        print(game,result[game],flush=True)
    (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
