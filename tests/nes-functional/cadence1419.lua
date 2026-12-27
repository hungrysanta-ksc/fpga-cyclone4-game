-- SPDX-License-Identifier: MIT
-- No frame hashes: compare every visible pixel with the prior one and two frames.
local f=assert(io.open(@OUT@,"wb"))
local last,older=nil,nil
local n,polls,mask,writes,reads=0,0,0,0,0
emu.addEventCallback(function()
 emu.setInput({},0)
 polls=polls+1
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if (a&7)==1 then mask=v elseif (a&7)==7 then writes=writes+1 end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function() reads=reads+1 end,emu.callbackType.read,0x4016,0x4016)
emu.addEventCallback(function()
 local s=emu.getState()
 local b=emu.getScreenBuffer()
 local dim=emu.getScreenSize()
 assert(dim.width==256 and dim.height==240 and #b==61440)
 local all,diff,diff2,contrast=0,0,0,0
 local lo,hi=2049,59392
 for i=lo,hi do
  local p=b[i]
  if not last or last[i]~=p then diff=diff+1 end
  if not older or older[i]~=p then diff2=diff2+1 end
  if p~=b[lo] then contrast=contrast+1 end
 end
 all=diff
 for i=1,2048 do
  if not last or last[i]~=b[i] then all=all+1 end
  if not last or last[hi+i]~=b[hi+i] then all=all+1 end
 end
 f:write(table.concat({n,s.frameCount,s.masterClock,s['ppu.scanline'],s['ppu.cycle'],all,diff,diff2,contrast,b[lo],mask,writes,reads,polls},' '),'\n')
 n=n+1
 if n%128==0 then f:flush() end
 older,last=last,b
 writes,reads,polls=0,0,0
 if n>=3620 then f:close();emu.stop(0) end
end,emu.eventType.endFrame)
