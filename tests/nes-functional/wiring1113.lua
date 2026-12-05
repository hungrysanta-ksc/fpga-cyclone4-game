-- Observe CPU writes only. A zero count does not rule out later use.
local out=assert(io.open(@OUT@,'wb'))
local mapper,frame,reg= @MAPPER@,0,0
local addr,bank,extra={},{},{}
local function count(t,n) t[n]=(t[n] or 0)+1 end
emu.addMemoryCallback(function(a,v)
 if mapper==1 then
  count(addr,a&0xe000)
 elseif mapper==22 or mapper==25 then
  count(addr,a&0xf0ff)
 elseif mapper==2 then
  count(addr,a&0xf000)
 elseif a<0x6000 then
  count(extra,v)
 elseif a>=0x8000 then
  local p=a&0xe001
  count(addr,p)
  if p==0x8000 then reg=v&7 end
  if p==0x8001 and reg<6 then count(bank,v) end
 end
end,emu.callbackType.write,0x4020,0xffff)
emu.addEventCallback(function()
 emu.setInput({start=frame>=90 and frame<640 and frame%101<5,a=frame>=140 and frame%61<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame==1200 then
  for i,t in ipairs({addr,bank,extra}) do
   for n,k in pairs(t) do out:write(string.pack('<I1I2I4',i,n,k)) end
  end
  out:close()
  emu.stop(0)
 end
end,emu.eventType.endFrame)
