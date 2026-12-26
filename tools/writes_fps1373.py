# SPDX-License-Identifier: MIT
"""Trace PPU mask at the collector boundary and physical pattern RAM writes, no controls."""
from capture_fps1373 import OUT,r,patch,rom
import json
if __name__=='__main__':
    root=OUT/'capture'
    dst=root/'tests/nes-functional/trace1373.lua'
    dst.write_text("""local out=assert(io.open(@OUT@,"wb"))
local frame,mask,pages,n,last=0,0,0,0,0
local function watch() return (frame>=775 and frame<=890) or (frame>=1450 and frame<=1475) or (frame>=2965 and frame<=3035) end
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if (a&7)==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 if not watch() then return end
 local p=emu.convertAddress(a,emu.memType.nesPpuMemory,emu.cpuType.nes)
 if p.memType==emu.memType.nesChrRam then
   pages=pages | (1<<(p.address>>10));n=n+1
   local s=emu.getState();last=s['ppu.scanline']*341+s['ppu.cycle']
 end
end,emu.callbackType.write,0,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
emu.addEventCallback(function()
 frame=frame+1
 if frame>3036 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
emu.addEventCallback(function()
 if watch() then out:write(table.concat({frame,mask,pages,n,last},' '),'\\n') end
 pages=0;n=0;last=0
end,emu.eventType.startFrame)
""")
    with patch.object(r,'ROOT',root):
        d=r.run_script('writes',rom('kuro'),'trace1373',root)
    rows=[list(map(int,x.split())) for x in d.splitlines()]
    assert len(rows)>200 and any(v[3] for v in rows)
    (root/'writes.json').write_text(json.dumps(rows))
    for x in rows:
        if 840<=x[0]<=865 or x[0] in (1455,1470,2985,3000):print(x)
