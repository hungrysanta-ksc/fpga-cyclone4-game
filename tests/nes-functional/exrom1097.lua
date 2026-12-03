-- Record mapper changes and periodic thumbnails for locating the actual transitions.
local out=assert(io.open(@OUT@,"wb"))
local frame=0
local regs={}
emu.addEventCallback(function()
 emu.setInput({a=@PRESS@ and (frame%8)<4},0)
end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if regs[a]==v and a~=0x5130 then return end
 regs[a]=v
 local s=emu.getState()
 out:write(string.format("W %d %d %d %04x %02x\n",frame,s["ppu.scanline"],s["ppu.cycle"],a,v))
end,emu.callbackType.write,0x5100,0x5130)
emu.addEventCallback(function()
 frame=frame+1
 if frame%60==0 then
  local p=emu.getScreenBuffer()
  local t={}
  for y=0,239,2 do for x=0,255,2 do
   local c=p[y*256+x+1] or 0
   t[#t+1]=string.char((c>>16)&255,(c>>8)&255,c&255)
  end end
  out:write(string.format("F %d\n",frame),table.concat(t),"\n")
 end
 if frame==@STOP@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
