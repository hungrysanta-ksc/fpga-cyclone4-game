-- SPDX-License-Identifier: MIT
local out=assert(io.open(@OUT@,'wb'))
local frame,sel=0,0
local chr={0,0,0,0}
local count=0
local nt,attr=0,0
emu.addEventCallback(function()
 emu.setInput({start=frame>=90 and frame<560 and frame%109<5,a=frame>600 and frame%37<6,right=frame>=650 and frame%160<62,b=frame>650 and frame%13<4},0)
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(addr,v)
 if addr==0x8000 then sel=v end
 if addr==0x8001 and sel>=2 and sel<6 then chr[sel-1]=v end
end,emu.callbackType.write,0x8000,0x8001)
emu.addEventCallback(function()
 frame=frame+1
 if frame==@FIRST@ then
  emu.addMemoryCallback(function(addr,v)
   if addr&0x3ff>=0x3c0 then
    attr=(v>>((nt&2)|((nt>>4)&4)))&3
   else
    nt=addr
   end
  end,emu.callbackType.read,0x2000,0x2fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
  emu.addMemoryCallback(function(addr,v)
   if addr&8==0 then return end
   local phys=chr[1+((addr>>10)&3)]*1024+(addr&1023)
   if count==0 or count%1024==100 then
    local s=emu.getState()
    local p=emu.convertAddress(addr,emu.memType.nesPpuMemory,emu.cpuType.nes)
    assert(p.address==phys)
    out:write(string.pack('<I4I4I4I4',65535,count,s['ppu.scanline']&65535,s['ppu.cycle']))
   end
   count=count+1
   out:write(string.pack('<I4',(attr<<16)|(phys&7)|((phys>>4)<<3)))
  end,emu.callbackType.read,0x1000,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
 end
 if frame>@FIRST@ then
   out:write(string.pack('<I4I4I4',65534,frame-1,count))
 end
 count=0
 if frame>=@LAST@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
