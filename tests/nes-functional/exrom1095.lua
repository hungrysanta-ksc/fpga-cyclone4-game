-- Snapshot the first game IRQ after the same reference marker as 1086.
local out=assert(io.open(@OUT@,"w"))
local frame,active,vector=0,false,false
local m=emu.memType
local function emit(k,a,v) out:write(string.format("%x %x %x\n",k,a,v)) end
emu.addMemoryCallback(function(a,v)
  if not active then emit(0,a,v) end
end,emu.callbackType.write,0x5100,0x52ff)
emu.addEventCallback(function()
  emu.setInput({start=frame>200 and frame%241<5,a=frame>310 and frame%97<5},0)
end,emu.eventType.inputPolled)
local count=0
local function bus(a,v,write)
  if not active then
    if a~=0xfffe or write then return end
    active=true
    local s=emu.getState()
    for i,key in ipairs({"cpu.a","cpu.x","cpu.y","cpu.sp"}) do emit(1,i,s[key]) end
    for i=0,2047 do emit(2,i,emu.read(i,m.nesInternalRam)) end
    for i=0,1023 do emit(3,i,emu.read(i,m.nesMapperRam)) end
    for i=0,8191 do emit(4,i,emu.read(i+0x6000,m.nesMemory,true)) end
  end
  emit(write and 6 or 5,a,v)
  count=count+1
  if count>=512 then out:close();emu.stop(0) end
end
emu.addEventCallback(function()
  frame=frame+1
  if frame==@START@ then
    emu.addMemoryCallback(function(a,v) bus(a,v,false) end,emu.callbackType.read,0,0xffff)
    emu.addMemoryCallback(function(a,v) bus(a,v,true) end,emu.callbackType.write,0,0xffff)
  end
  if frame>@START@+16 then out:close();emu.stop(1) end
end,emu.eventType.endFrame)
