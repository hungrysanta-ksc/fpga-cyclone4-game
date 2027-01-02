-- Cold boot reference, isolated SRAM and no external cart database.
local out=assert(io.open(@OUT@,'wb'))
local m=emu.memType
local pins=assert(io.open(@PINS@,'w'))
local t,count,hi=0,0,0
emu.addMemoryCallback(function(a,v)
 pins:write(string.format("0 %x %x\n",a,v))
 count=count+1
 if a>=0x5114 and a<=0x5117 then hi=hi+1 end
end,emu.callbackType.write,0x5000,0x5fff)
emu.addMemoryCallback(function(a,v)
 pins:write(string.format("3 %x %x\n",a,v))
end,emu.callbackType.write,0x2000,0x2000)
-- Inspect live pattern reads around the two changes of sprite size.
-- CPU writes to PPUCTRL may precede a change to Mesen's cached view.
local watch=false
emu.addMemoryCallback(function(a,v)
 if not watch then return end
 local s=emu.getState()
 local line,dot=s['ppu.scanline'],s['ppu.cycle']
 if line>=-1 and line<240 and (s['ppu.mask.backgroundEnabled'] or s['ppu.mask.spritesEnabled']) then
  if a>=0x2000 then
   pins:write(string.format("6 %x 0\n",a))
   return
  end
  local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
  assert(p.memType==m.nesChrRom)
  local kind=(dot>=257 and dot<=320) and 5 or 4
  pins:write(string.format("%d %x %x\n",kind,a|((line+1)<<16),p.address))
 end
end,emu.callbackType.read,0,0x2fff,emu.cpuType.nes,m.nesPpuMemory)
emu.addEventCallback(function()
 emu.setInput({start=t>=90 and t<900 and t%97<5,a=t>=300 and t%36<5,
  b=t>600 and t%29<6,right=t>900 and t%240<100},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 t=t+1
 if watch then pins:write("7 0 0\n") end
 watch=(t>=1261 and t<=1265) or (t>=1508 and t<=1518)
 if pins then
  for a=0x8000,0xe000,8192 do
   local p=emu.convertAddress(a,m.nesMemory,emu.cpuType.nes)
   if p.memType==m.nesPrgRom then
   pins:write(string.format("1 %x %x\n",a,p.address)) end
  end
  if t>2 then for a=0,0x1c00,1024 do
   local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
   assert(p.memType==m.nesChrRom)
   pins:write(string.format("2 %x %x\n",a,p.address))
  end end
 end
 if t%120==0 or t>1160 and t<1420 and t%20==0 then
  local png=emu.takeScreenshot()
  out:write(string.pack('<I4I4I4I4',t,count,hi,#png),png)
 end
 if t==2400 then if pins then pins:close() end out:close() emu.stop(0) end
end,emu.eventType.endFrame)
