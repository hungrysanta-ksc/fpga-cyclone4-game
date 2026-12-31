# SPDX-License-Identifier: MIT
"""Separately check NES polling of the 2-on 2-off waveform on local cartridges."""
from rtl_fps1472 import OUT
from nes_library1458 import rom
from unittest.mock import patch
from collections import Counter
import probe_surom1085 as ref
import json
LUA="""local out=assert(io.open(@OUT@,"wb"))
local f,n,buttons=0,8,0
emu.addEventCallback(function()
 emu.setInput({start=f>80 and f<500 and f%97<4,a=f>=500 and f<860 and f%4<2,b=f>=860 and f%4<2},0)
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if (v&1)==0 then n=0;buttons=0 end
end,emu.callbackType.write,0x4016,0x4016)
emu.addMemoryCallback(function(a,v)
 if n<8 then
  buttons=buttons|((v&1)<<n)
  n=n+1
  if n==8 and f>=500 then out:write(f,' ',buttons,'\\n') end
 end
end,emu.callbackType.read,0x4016,0x4016)
emu.addEventCallback(function()
 f=f+1
 if f==1220 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
if __name__=='__main__':
    root=OUT/'poll'
    path=root/'tests/nes-functional/poll.lua'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(LUA)
    result={}
    for crc in (0x680b27f3,0x7aabbb0c,0x7c1cf5fe):
        key=hex(crc)
        with patch.object(ref,'ROOT',root):
            data=ref.run_script(key,rom(crc),'poll',root,disable_db=True)
        rows=dict(tuple(map(int,row.split())) for row in data.splitlines())
        result[key]=[dict(Counter(v for i,v in rows.items() if lo<=i<lo+350)) for lo in (505,865)]
        print(key,result[key],flush=True)
    (root/'game.json').write_text(json.dumps(result,indent=2))
