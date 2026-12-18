-- SPDX-License-Identifier: MIT
-- No controls. Logical frame changes, not the cartridge's display rate.
local out=assert(io.open(@OUT@,'w'))
local ctrl,mask=0,0
emu.addMemoryCallback(function(a,v)
  if a==0x2000 then ctrl=v else mask=v end
end,emu.callbackType.write,0x2000,0x2001)
local last,frame=nil,0
local m=emu.memType
local previous={}
local function delta(kind,size)
  local n=0
  local old=previous[kind] or {}
  for i=0,size-1 do
    local value=emu.read(i,kind)
    if old[i]~=value then n=n+1 end
    old[i]=value
  end
  previous[kind]=old
  return n
end
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  local screen=emu.getScreenBuffer()
  local changed=0
  if last then
    for i=1,#screen do if screen[i]~=last[i] then changed=changed+1 end end
  end
  last=screen
  out:write(frame,' ',changed,' ',delta(m.nesNametableRam,2048),' ',delta(m.nesSpriteRam,256),' ',delta(m.nesPaletteRam,32),'\n')
  local bytes={}
  for i=0,255 do bytes[i+1]=string.format('%02x',previous[m.nesSpriteRam][i]) end
  out:write(ctrl,' ',mask,' ',table.concat(bytes),'\n')
  if frame==3600 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
