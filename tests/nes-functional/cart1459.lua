-- Cold boot reference, isolated SRAM and no external cart database.
local out=assert(io.open(@OUT@,'wb'))
local m=emu.memType
local save=@SAVE@
if save then
 local f=assert(io.open(save,'rb'))
 local raw=f:read('*a'):sub(37)
 f:close()
 assert(#raw==8192 and emu.getMemorySize(m.nesSaveRam)==8192)
 for i=0,8191 do emu.write(i,raw:byte(i+1),m.nesSaveRam) end
 for i=0,8191 do assert(emu.read(i,m.nesSaveRam)==raw:byte(i+1)) end
end
local pins
if not save then pins=assert(io.open(@PINS@,'w')) end
local t=0
local count,hi=0,0
emu.addMemoryCallback(function(a,v)
 if pins then pins:write(string.format("0 %x %x\n",a,v)) end
 count=count+1
 if not save and a>=0xb000 and a<0xf000 and (a&64)~=0 and (v&16)~=0 then hi=hi+1 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 local n=t%240
 if save and t>=750 then
  local k=(t-750)%280
  emu.setInput({a=k<5 or k>=105 and k<110 or k>=142 and k<147,
    down=k>=38 and k<91 and (k-38)%22<5,
    b=k>=180 and k%24<4},0)
  return
 end
 emu.setInput({start=t>=75 and t<650 and t%90<5,a=t>370 and n%40<5 and n<160,
   down=t>840 and (n==60 or n==100),b=t>840 and (n>=166 and n<171 or n>=195 and n<201 or n>=220 and n<225)},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 t=t+1
 if pins then
  for a=0x8000,0xe000,8192 do
   local p=emu.convertAddress(a,m.nesMemory,emu.cpuType.nes)
   assert(p.memType==m.nesPrgRom)
   pins:write(string.format("1 %x %x\n",a,p.address))
  end
  for a=0,0x1c00,1024 do
   local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
   assert(p.memType==m.nesChrRom)
   pins:write(string.format("2 %x %x\n",a,p.address))
  end
 end
 if t%120==0 or t>1160 and t<1420 and t%20==0 then
  local png=emu.takeScreenshot()
  out:write(string.pack('<I4I4I4I4',t,count,hi,#png),png)
 end
 if t==2400 then if pins then pins:close() end out:close() emu.stop(0) end
end,emu.eventType.endFrame)
