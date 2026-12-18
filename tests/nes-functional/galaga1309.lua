-- SPDX-License-Identifier: MIT
-- Local-only reference from unmodified ROM, no controller input.
local out=assert(io.open(@OUT@,'wb'))
local frame,ctrl,mask=0,0,0
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if a==0x2000 then ctrl=v else mask=v end
end,emu.callbackType.write,0x2000,0x2001)
local function dump(kind,n)
 local row={}
 for i=0,n-1 do row[#row+1]=string.char(emu.read(i,kind)) end
 return table.concat(row)
end
local pending,snapshot
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 -- takeScreenshot returns the last completed picture at endFrame.
 if pending then
   local image=emu.takeScreenshot()
   out:write(pending,' ',#image,'\n',snapshot,image)
 end
 pending=nil
 if frame<=310 or (frame>=3271 and frame<=3600) then
   local s=emu.getState()
   pending=table.concat({frame,ctrl,mask,s['ppu.tmpVideoRamAddr']},' ')
   snapshot=dump(m.nesNametableRam,2048)..dump(m.nesSpriteRam,256)..dump(m.nesPaletteRam,32)
 end
 if frame==3601 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
