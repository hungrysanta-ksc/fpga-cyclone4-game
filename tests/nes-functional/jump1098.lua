-- Trace mapper-visible bus activity over consecutive complete frames.
local out=assert(io.open(@OUT@,"w"))
local m=emu.memType
local frame=0
local start=@START@
local function emit(k,a,v)
  out:write(string.format("%x %x %x\n",k,a,v))
end
emu.addMemoryCallback(function(a,v)
  local t=assert(emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes))
  assert(t.memType==m.nesChrRam and t.address<32768)
  emit(6,a,v)
  emit(7,t.address,v)
end,emu.callbackType.write,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
local function cpu(a,v)
  local s=emu.getState()
  emit(2,a,v)
  emit(3,s["ppu.scanline"]+1,s["ppu.cycle"])
end
emu.addMemoryCallback(function(a,v)
  if a<0x5c00 or frame>=start then emit(0,a,v) end
end,emu.callbackType.write,0x5100,0x5fff)
emu.addMemoryCallback(function(a,v) emit(0,0x2000,v) end,emu.callbackType.write,0x2000,0x2000)
emu.addEventCallback(function()
  emu.setInput({start=frame>200 and frame%241<5,a=frame>310 and frame%97<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  if frame==start then
    for i=0,32767 do emit(8,i,emu.read(i,m.nesChrRam)) end
    for i=0,1023 do emit(4,i,emu.read(i,m.nesMapperRam)) end
    emu.addMemoryCallback(cpu,emu.callbackType.read,0x5204,0x5204)
    emu.addMemoryCallback(cpu,emu.callbackType.read,0xfffa,0xfffb)
    emu.addMemoryCallback(function(a,v) emit(1,a,v) end,
       emu.callbackType.read,0,0x2fff,emu.cpuType.nes,m.nesPpuMemory)
  end
  if frame>=start then emit(5,frame,0) end
  if frame==start+8 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
