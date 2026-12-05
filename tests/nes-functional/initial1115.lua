-- First mapper-controlled NT selection, PPU data writes and first visible mask.
local f=assert(io.open(@OUT@,'wb'))
local frame,order,serial,bits=0,0,0,0
local seen={}
local function log(kind,a,v)
 if seen[kind] then return end
 order=order+1
 seen[kind]=true
 f:write(string.format("%s %d %d %04x %02x\n",kind,order,frame,a,v))
end
emu.addMemoryCallback(function(a,v)
 if @MMC1@ then
  if v>=128 then bits,serial=0,0
  else
   serial=serial|((v&1)<<bits)
   bits=bits+1
   if bits==5 then
    if a<0xa000 then log("control",a,serial) end
    bits,serial=0,0
   end
  end
 elseif (a&0xe001)==0xa000 then log("control",a,v) end
end,emu.callbackType.write,0x8000,0xffff)
emu.addMemoryCallback(function(a,v)
 if (a&7)==7 then log("data",a,v) end
 if (a&7)==1 and (v&24)~=0 then log("render",a,v) end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addEventCallback(function()
 frame=frame+1
 if frame==1200 then f:close();emu.stop(0) end
end,emu.eventType.endFrame)
