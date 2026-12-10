-- Log only when the PPU produces the first non-uniform inner field.
local out=assert(io.open(@OUT@,"w"))
local frame,visible,mask=0,0,0
emu.addMemoryCallback(function(a,v)mask=v end,emu.callbackType.write,0x2001,0x2001)
emu.addEventCallback(function()
 frame=frame+1
 local pixels=emu.getScreenBuffer()
 local base=pixels[8*256+16]
 local different=false
 for i=8*256+16,232*256-16 do
  if pixels[i]~=base then different=true break end
 end
 out:write(string.format("%d %02x %d\n",frame,mask,different and 1 or 0))
 if different then visible=visible+1 end
 if visible>=3 or frame>=240 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
