-- MMC4 switches after the pattern read. Preserve the order of triggers and
-- the next mapped fetch, including dummy tile fetches during sprite evaluation.
local out=assert(io.open(@OUT@,"w"))
local m=emu.memType
local frame=0
local function sample(kind,a,v)
  out:write(string.format("%x %x %x %x\n",kind,a,v,frame))
end
emu.addMemoryCallback(function(a,v) sample(0,a,v) end,emu.callbackType.write,0x8000,0xffff)
local record_next=false
local function record(a)
  local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
  if p and p.memType==m.nesChrRom then sample(2,a,p.address) end
end
emu.addMemoryCallback(function(a,v)
  local key=a&0xff8
  local trigger=key==0xfd8 or key==0xfe8
  if trigger or record_next then record(a) end
  record_next=trigger
end,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
emu.addEventCallback(function()
  emu.setInput({start=frame>200 and frame%241<5,a=frame>310 and frame%97<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  for a=0x8000,0xe000,8192 do
    local p=emu.convertAddress(a,m.nesMemory,emu.cpuType.nes)
    if p and p.memType==m.nesPrgRom then sample(1,a,p.address) end
  end
  if frame==600 then out:write("END 600\n");out:close();emu.stop(0) end
end,emu.eventType.endFrame)
