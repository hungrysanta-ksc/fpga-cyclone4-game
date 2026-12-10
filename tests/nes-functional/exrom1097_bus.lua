-- Retain the immediately adjacent pattern reads and mask for each bank write.
local out=assert(io.open(@OUT@,"w"))
local frame,mask,untilRead=0,0,0
local function emit(k,a,v)
 local s=emu.getState()
 out:write(string.format("%s %d %d %d %04x %02x %02x\n",k,frame,s["ppu.scanline"],s["ppu.cycle"],a,v,mask))
end
emu.addEventCallback(function()
 emu.setInput({a=@PRESS@ and frame%8<4},0)
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v) mask=v end,emu.callbackType.write,0x2001,0x2001)
emu.addEventCallback(function()
 frame=frame+1
 if frame==@START@ then
  emu.addMemoryCallback(function(a,v)
    if a==0x5104 or a>=0x5120 then emit("W",a,v);untilRead=2 end
  end,emu.callbackType.write,0x5104,0x5130)
  emu.addMemoryCallback(function(a,v)
   if untilRead>0 then emit("P",a,v);untilRead=untilRead-1 end
  end,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,emu.memType.nesPpuMemory)
 end
 if frame==@START@+24 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
