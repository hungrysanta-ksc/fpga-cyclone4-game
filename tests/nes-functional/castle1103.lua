local bus=assert(io.open(@BUS@,'w'))
local log=assert(io.open(@LOG@,'w'))
local frame,mask,ctrl=0,0,0
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if a==0x2000 then ctrl=v else mask=v end
end,emu.callbackType.write,0x2000,0x2001)
for _,pc in ipairs({0x8022,0xfb36,0xfe62,0xfb68}) do
 emu.addMemoryCallback(function(a,v)
  if frame<30 then bus:write(string.format('exec %d %04x %02x %02x\n',frame,a,v,emu.read(a,m.nesMemory))) end
 end,emu.callbackType.exec,pc,pc)
end
emu.addMemoryCallback(function(a,v)
 if frame<20 then bus:write(string.format('%d %04x %02x %04x\n',frame,a,v,emu.getState()['cpu.pc'] or 0)) end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then
  local p=assert(io.open(@SHOT@..frame..'.png','wb'))
  p:write(emu.takeScreenshot());p:close()
  log:write(table.concat({frame,mask,ctrl},' '),'\n')
 end
 if frame==@FRAME@ then bus:close();log:close();emu.stop(0) end
end,emu.eventType.endFrame)
