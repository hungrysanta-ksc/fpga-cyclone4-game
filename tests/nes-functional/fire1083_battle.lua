local out=assert(io.open(ROOT.."/battle.tsv","w"))
local tape=assert(io.open(ROOT.."/battle-map.tsv","w"))
local selected={[117]=true,[118]=true,[150]=true,[240]=true}
local regs={bits(33,39,255),bits(33,47,255),bits(33,55,255),bits(34,0,255),
            bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
local mode=bits(33,10,3)<<6
for i=0,7 do tape:write(string.format("0 8000 %x\n0 8001 %x\n",mode+i,regs[i+1])) end
tape:write(string.format("0 8000 %x\n",mode+bits(33,7,7)))
for half=0,1 do tape:write(string.format("1 %x 0\n",half*4096+(bits(35,50+half,1)==1 and 0xfe8 or 0xfd0))) end
emu.addMemoryCallback(function(a,v)
 if field>=0 then tape:write(string.format("0 %x %x\n",a,v)) end
end,emu.callbackType.write,0x8000,0x9fff)
emu.addMemoryCallback(function(a)
 if field<0 then return end
 if selected[field] then
  local t=assert(emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes))
  assert(t.memType==m.nesChrRom or t.memType==m.nesChrRam)
  tape:write(string.format("2 %x %x\n",a,t.address+(t.memType==m.nesChrRam and 0x220000 or 0x200000)))
 elseif (a&0xff8)==0xfd0 or (a&0xff8)==0xfe8 then tape:write(string.format("1 %x 0\n",a)) end
end,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
emu.addMemoryCallback(function(a)
 if field>=0 and ((a&0xff8)==0xfd0 or (a&0xff8)==0xfe8) then tape:write(string.format("1 %x 0\n",a)) end
end,emu.callbackType.write,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
local function read_pattern(a)
 if field<0 then return end
 local s=emu.getState()
 local y,x=s["ppu.scanline"],s["ppu.cycle"]
 if y<0 or y>2 or x<96 or x>140 then return end
 local t=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
 out:write(string.format("CHR %d %d %d %04x %d %05x\n",field,y,x,a,t.memType,t.address))
end
for _,off in ipairs({0xfd0,0xfd8,0xfe8,0x1fd0,0x1fd8,0x1fe8}) do
 emu.addMemoryCallback(read_pattern,emu.callbackType.read,off,off+7,emu.cpuType.nes,m.nesPpuMemory)
end
emu.addEventCallback(function()
 emu.setInput({a=field>=3 and field<9},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if field<0 then pending=true;return end
 field=field+1
 if selected[field] then tape:write(string.format("3 %x 0\n",field)) end
 if field<=8 or field==12 or field%30==0 then
  local pix=emu.getScreenBuffer()
  local f=assert(io.open(ROOT.."/battle-"..field..".ppm","wb"))
  f:write("P6\n256 240\n255\n")
  for y=0,239 do
   local row={}
   for x=0,255 do local v=pix[y*256+x+1]; row[x+1]=string.char(v>>16&255,v>>8&255,v&255) end
   f:write(table.concat(row))
  end
  f:close()
 end
 if field==360 then out:write("END\n");out:close();tape:close();emu.stop(0) end
end,emu.eventType.endFrame)
