# SPDX-License-Identifier: MIT
"""Sample MMC3 PRG and CHR mappings at frame end. Replay all writes in order."""
import json
import struct
import sys
from unittest.mock import patch
from play_boards1331 import OUT,GAMES,CARTS,rom
import probe_surom1085 as ref


def collect(game):
    root=OUT/'streams'
    work=root/'tests/nes-functional'
    work.mkdir(parents=True,exist_ok=True)
    stop={'cup':1000,'flash':1060}.get(game,1200)
    lua="""local out=assert(io.open(@OUT@,"wb"))
local frame=0
local m=emu.memType
emu.addEventCallback(function()
 emu.setInput({start=frame>120 and frame<@STOP@ and frame%137<5,a=frame>220 and frame%59<5,right=frame>1250 and frame%120<58},0)
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 out:write(string.pack('<I2B',a,v))
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 out:write(string.pack('<I2',0))
 for i=0,3 do out:write(string.char(emu.convertAddress(0x8000+i*8192,m.nesMemory).address>>13)) end
 for i=0,7 do out:write(string.char(emu.convertAddress(i*1024,m.nesPpuMemory,emu.cpuType.nes).address>>10)) end
 frame=frame+1
 if frame>=7212 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
    (work/'trace1331.lua').write_text(lua)
    with patch.object(ref,'ROOT',root):
        events=ref.run_script(game,rom(game),'trace1331',root,disable_db=True,STOP=stop)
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
                banks=events[i:i+12]
                prg.update(banks[:4])
                chr_pages.update(banks[4:])
                print(0,*banks,file=fp)
                i+=12
    _,p,c,_=CARTS[GAMES[game][0]]
    assert i==len(events) and frames==7212 and writes and max(prg)<(1<<(p-13)) and max(chr_pages)<(1<<(c-10))
    return dict(frames=frames,writes=writes,prg8=sorted(prg),chr1=sorted(chr_pages))


if __name__=='__main__':
    result={}
    for game in sys.argv[1:] or GAMES:
        result[game]=collect(game)
        print(game,result[game],flush=True)
    (OUT/'streams/report.json').write_text(json.dumps(result,indent=2))
