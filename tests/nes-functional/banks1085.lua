local out=assert(io.open(@OUT@,"w"))
local frame=0
local function sample(kind,a,v,time)
  out:write(string.format("%x %x %x %x\n",kind,a,v,time))
end
emu.addMemoryCallback(function(a,v)
  if a>=0x8000 or a<0x5c00 then
    sample(0,a,v,emu.getState().masterClock)
  end
end,emu.callbackType.write,0x5000,0xffff)
emu.addEventCallback(function()
  emu.setInput({start=frame>200 and frame%241<5,a=frame>310 and frame%97<5},0)
end,emu.eventType.inputPolled)
local types={[emu.memType.nesPrgRom]=1,[emu.memType.nesChrRom]=2,
             [emu.memType.nesChrRam]=3,[emu.memType.nesSaveRam]=4}
local function pins(a,memory)
  local p=emu.convertAddress(a,memory,emu.cpuType.nes)
  if p and types[p.memType] then sample(types[p.memType],a,p.address,frame) end
end
emu.addEventCallback(function()
  frame=frame+1
  for a=0x6000,0xe000,8192 do pins(a,emu.memType.nesMemory) end
  for a=0,0x1c00,1024 do pins(a,emu.memType.nesPpuMemory) end
  if frame%60==0 then
    local hash=0
    for _,v in ipairs(emu.getScreenBuffer()) do hash=((hash*31)~v)&0xffffffff end
    sample(5,0,hash,frame)
  end
  if frame==3600 then out:write("END 3600\n");out:close();emu.stop(0) end
end,emu.eventType.endFrame)
