local f = assert(io.open(ROOT.."/mesen-fields.tsv","w"))
local read_ram,read_rom,written,banks,irq_enable = 0,0,0,{},0
local frame = 0
local mem = emu.memType
local tape
local function record_chr(a)
  if frame~=299 and frame~=599 then return end
  local p=assert(emu.convertAddress(a,mem.nesPpuMemory,emu.cpuType.nes))
  local base=0x200000
  if p.memType==mem.nesChrRam then base=0x220000 else assert(p.memType==mem.nesChrRom) end
  tape:write(string.format('2 %04x %06x\n',a,base+p.address))
end
if TRACE then
  tape=assert(io.open(ROOT..'/chapter.chr','w'))
  -- Before the selected frame only a mapper write or a latch-changing access
  -- can affect the subsequent pattern mapping. Include PPU writes as well.
  for _,a in ipairs({0xfd0,0xfe8,0x1fd0,0x1fe8}) do
    for _,kind in ipairs({emu.callbackType.read,emu.callbackType.write}) do
      emu.addMemoryCallback(function(addr,v)
        if frame~=299 and frame~=599 then tape:write(string.format('1 %04x 0\n',addr)) end
      end,kind,a,a+7,emu.cpuType.nes,mem.nesPpuMemory)
    end
  end
end
local device_reads,pressed_bits,polls=0,0,0
emu.addMemoryCallback(function(a,v)
  device_reads=device_reads+1
  if (v&1)~=0 then pressed_bits=pressed_bits+1 end
end,emu.callbackType.read,0x4016,0x4016)
emu.addMemoryCallback(function(a,v)
  written=written+1
  if tape then tape:write(string.format('0 %04x %02x\n',a,v)) end
  if (a&0xe001)==0xe001 then irq_enable=irq_enable+1 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
  polls=polls+1
  local pad={}
  if PLAY then
    pad={start=frame>=60 and frame<1700 and frame%100<45,
         a=frame>=65 and frame%70>=45,b=frame>=550 and frame<=650,
         right=frame>=1900 and frame%400<40}
  end
  emu.setInput(pad,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  if frame<=150 or frame%20==0 then
    for a=0,0x1000,0x1000 do
      local r=emu.convertAddress(a,mem.nesPpuMemory,emu.cpuType.nes)
      assert(r)
      if r.memType==mem.nesChrRom then read_rom=read_rom+1;banks[r.address>>12]=true
      else assert(r.memType==mem.nesChrRam);read_ram=read_ram+1 end
    end
    local p=emu.getScreenBuffer();local hist,hash={},0
    for _,v in ipairs(p) do hist[v]=true;hash=((hash*31)~v)&0xffffffff end
    local colors=0;for _ in pairs(hist) do colors=colors+1 end
    f:write(string.format("%d %d %08x %d\n",frame,colors,hash,written))
    if frame%300==0 or frame==60 or frame==120 or frame==150 then
      local pic=assert(io.open(ROOT.."/ref-"..frame..".ppm","wb"))
      pic:write("P6\n256 240\n255\n")
      for y=0,239 do
        local row={}
        for x=0,255 do local v=p[y*256+x+1]; row[x+1]=string.char((v>>16)&255,(v>>8)&255,v&255) end
        pic:write(table.concat(row))
      end
      pic:close()
    end
  end
  if TRACE and frame==299 then
    tape:write('3 012c 0\n')
    for _,kind in ipairs({emu.callbackType.read,emu.callbackType.write}) do
      emu.addMemoryCallback(record_chr,kind,0,0x1fff,emu.cpuType.nes,mem.nesPpuMemory)
    end
  elseif TRACE and frame==599 then
    tape:write('3 0258 0\n')
  elseif TRACE and frame==600 then
    tape:close();f:close();emu.stop(0)
  elseif frame==3600 then
    local n=0;for _ in pairs(banks) do n=n+1 end
    f:write(string.format("PAD %d %d %d\n",polls,device_reads,pressed_bits))
    f:write(string.format("END %d %d %d %d %d %d\n",frame,read_rom,read_ram,n,written,irq_enable))
    f:close();emu.stop(0)
  end
end,emu.eventType.endFrame)
