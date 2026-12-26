# SPDX-License-Identifier: MIT
"""Trace PPU mask at the collector boundary and physical pattern RAM writes, no controls."""
from prepare_fps1376 import OUT
from capture_fps1373 import r,patch,rom
import json
if __name__=='__main__':
    root=OUT/'capture'
    dst=root/'tests/nes-functional/trace1376.lua'
    dst.parent.mkdir(exist_ok=True,parents=True)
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
   if frame>=845 and frame<=848 then out:write(table.concat({frame,p.address,v,last},' '),'\\n') end
 end
end,emu.callbackType.write,0,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
emu.addEventCallback(function()
 frame=frame+1
 if frame>850 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
emu.addEventCallback(function()
 pages=0;n=0;last=0
end,emu.eventType.startFrame)
""")
    with patch.object(r,'ROOT',root):
        d=r.run_script('writes',rom('kuro'),'trace1376',root)
    rows=[list(map(int,x.split())) for x in d.splitlines()]
    # Mesen endFrame precedes the negative pre-render scanline.
    # Use physical dot wrap, not the endFrame counter, to group stores.
    fr=846
    dot=-1
    for a in rows:
        if a[3]<dot:fr+=1
        a[0]=fr
        dot=a[3]
    assert [sum(v[0]==i for v in rows) for i in range(846,849)]==[251,2119,1726]
    assert len(rows)==4096 and set(row[1] for row in rows)==set(range(4096))
    (root/'writes.json').write_text(json.dumps(rows))
    for frame in range(846,849):
        a=[r for r in rows if r[0]==frame]
        print(frame,len(a),a[0],a[-1])
