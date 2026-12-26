# SPDX-License-Identifier: MIT
"""Trace PPU mask at the collector boundary and physical pattern RAM writes, no controls."""
from prepare_fps1376 import OUT as OLD
OUT=OLD.parent/'nes-window1390'
from capture_fps1373 import r,patch,rom
import json
if __name__=='__main__':
    root=OUT/'capture'
    dst=root/'tests/nes-functional/trace1390.lua'
    dst.parent.mkdir(exist_ok=True,parents=True)
    dst.write_text("""local out=assert(io.open(@OUT@,"wb"))
local frame,mask,pages,n,last=0,0,0,0,0
local function watch() return (frame>=775 and frame<=875) or (frame>=1450 and frame<=1475) or (frame>=1500 and frame<=3450) end
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if (a&7)==1 and mask~=v then
   mask=v
   if watch() then
     local s=emu.getState()
     out:write(table.concat({frame,-1,v,s['ppu.scanline']*341+s['ppu.cycle'],mask},' '),'\\n')
   end
 end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 if not watch() then return end
 local p=emu.convertAddress(a,emu.memType.nesPpuMemory,emu.cpuType.nes)
 if p.memType==emu.memType.nesChrRam then
   pages=pages | (1<<(p.address>>10));n=n+1
   local s=emu.getState();last=s['ppu.scanline']*341+s['ppu.cycle']
   out:write(table.concat({frame,p.address,v,last,mask},' '),'\\n')
 end
end,emu.callbackType.write,0,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
emu.addEventCallback(function()
 frame=frame+1
 if frame>3451 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
emu.addEventCallback(function()
 pages=0;n=0;last=0
end,emu.eventType.startFrame)
""")
    with patch.object(r,'ROOT',root):
        d=r.run_script('writes',rom('kuro'),'trace1390',root)
    rows=[list(map(int,x.split())) for x in d.splitlines()]
    # endFrame fires at the leading edge of scanline 240. Use the
    # startFrame numbering of the 1373 reference on both sides of it.
    for a in rows:
        a[0]+=int(a[3]<240*341)
    mask=[a for a in rows if a[1]==-1]
    (root/'mask.json').write_text(json.dumps(mask))
    rows=[a for a in rows if a[1]!=-1]
    assert [a[:4] for a in rows if 846<=a[0]<=848]==json.loads((OLD/'capture/writes.json').read_bytes())
    for first in (846,3044):
        group=[a for a in rows if first<=a[0]<first+3]
        assert [a[1] for a in group]==list(range(4096)) and all(a[4]==0 for a in group)
    (root/'writes.json').write_text(json.dumps(rows))
    for frame in sorted(set(a[0] for a in rows)):
        a=[r for r in rows if r[0]==frame]
        print(frame,len(a),a[0],a[-1])
