local out=assert(io.open(@OUT@,"w"))
local frame=0
emu.addMemoryCallback(function(a,v)
 if (a&7)~=1 then return end
 local s=emu.getState()
 out:write(string.format("%d %d %d %d\n",frame,s['ppu.scanline'],s['ppu.cycle'],v))
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function()
 emu.setInput({start=frame>=90 and frame<740 and frame%101<6,
 a=frame>125 and frame%43<6,right=frame>760 and frame%150<85},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if frame%30==0 then
  local pixels=emu.getScreenBuffer()
  local w=emu.getScreenSize().width
  if w==256 then
   local cols={}
   for y=190,231 do
    local unique={}
    for x=0,255 do unique[pixels[y*w+x+1]]=true end
    local n=0;for _ in pairs(unique)do n=n+1 end
    cols[#cols+1]=n
   end
   out:write('P ',frame,' ',table.concat(cols,' '),'\n')
  end
 end
 frame=frame+1
 if frame==3200 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
