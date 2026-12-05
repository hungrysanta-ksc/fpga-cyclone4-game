local out=assert(io.open(@OUT@,"w"))
local m=emu.memType
local frame=0
local function emit(k,a,v)
 out:write(string.format("%x %x %x\n",k,a,v))
end
local function write(a,v)
 emit(0,a,v)
end
emu.addMemoryCallback(write,emu.callbackType.write,0x4800,0x5fff)
emu.addMemoryCallback(write,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v)emit(4,a,v)end,emu.callbackType.read,0x4800,0x5fff)
local function sample()
 for i=0,3 do
  local a=0x8000+i*8192+19
  local t=emu.convertAddress(a,m.nesMemory,emu.cpuType.nes)
  if t and t.memType==m.nesPrgRom then emit(1,a,t.address) end
 end
 for i=0,11 do
  local a=i*1024+83
  local t=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
  if t and t.address>=0 then emit(t.memType==m.nesChrRom and 2 or 3,a,t.address) end
 end
end
emu.addEventCallback(function()
 emu.setInput({start=frame>260 and frame%171<5,a=frame>320 and frame%30<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame%5==0 then sample() end
 if frame==3600 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
