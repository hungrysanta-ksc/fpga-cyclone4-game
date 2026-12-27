-- SPDX-License-Identifier: MIT
local out=assert(io.open(@OUT@,"wb"))
local frame=0
emu.addEventCallback(function()
 emu.setInput({start=frame>=90 and frame<560 and frame%109<5,a=frame>600 and frame%37<6,right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4},0)
end,emu.eventType.inputPolled)
local sel=0
emu.addMemoryCallback(function(addr,v)
 if addr==0x8000 then sel=v end
 if addr==0x8001 and sel<6 and frame>=900 then
 local s=emu.getState()
 out:write(table.concat({frame,s["ppu.scanline"],s["ppu.cycle"],sel+8,v}, " "),"\n") end
end,emu.callbackType.write,0x8000,0x8001)
emu.addMemoryCallback(function(addr,v)
 if frame>=900 and (addr&7)~=7 and (addr&7)~=4 then
 local s=emu.getState()
 out:write(table.concat({frame,s['ppu.scanline'],s['ppu.cycle'],addr&7,v,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr']},' '),'\n')
 end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function()
 frame=frame+1
 if frame>=1500 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
