-- Replay an input route and record the MMC5 registers the program actually uses.
local bus=assert(io.open(@BUS@,"w"))
local summary=assert(io.open(@OUT@,"w"))
local frames=0
local reads={}
local product={}
local multiplicand,multiplier=nil,nil
local statusSeen={}
emu.addMemoryCallback(function(a,v)
  bus:write(string.format("0 %04x %02x\n",a,v))
  if a==0x5205 then multiplicand=v elseif a==0x5206 then multiplier=v end
end,emu.callbackType.write,0x5000,0x5bff)
emu.addMemoryCallback(function(a,v)
  local entry=reads[a] or {0,frames,{}}
  entry[1]=entry[1]+1
  entry[3][v]=true
  reads[a]=entry
  if a==0x5204 and not statusSeen[v] then
    summary:write(string.format("STATUS %d %02x\n",frames,v));statusSeen[v]=true
  end
  if (a==0x5205 or a==0x5206) and multiplicand and multiplier then
    local expected=multiplicand*multiplier
    if a==0x5206 then expected=expected>>8 end
    assert(v==(expected&255))
    product[a]=(product[a] or 0)+1
  end
end,emu.callbackType.read,0x5000,0x5bff)
emu.addEventCallback(function()
  emu.setInput({start=frames>200 and frames%241<5,a=frames>310 and frames%97<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frames=frames+1
  if frames%10==0 then
    for a=0x6000,0xe000,0x2000 do
      local p=emu.convertAddress(a,emu.memType.nesMemory,emu.cpuType.nes)
      local kinds={[emu.memType.nesPrgRom]=1,[emu.memType.nesSaveRam]=4,[emu.memType.nesWorkRam]=5}
      if p and kinds[p.memType] then bus:write(string.format("%d %04x %x\n",kinds[p.memType],a,p.address)) end
    end
    for a=0,0x2c00,1024 do
      local p=emu.convertAddress(a,emu.memType.nesPpuMemory,emu.cpuType.nes)
      assert(p)
      if a<0x2000 then
        assert(p.memType==emu.memType.nesChrRom or p.memType==emu.memType.nesChrRam)
        bus:write(string.format("2 %04x %x\n",a,p.address))
      else
        bus:write(string.format("3 %04x %x\n",a,p.address&2047))
      end
    end
    local colors,hash={},0
    for _,v in ipairs(emu.getScreenBuffer()) do colors[v]=true;hash=((hash*31)~v)&0xffffffff end
    local n=0;for _ in pairs(colors) do n=n+1 end
    summary:write(string.format("FRAME %d %d %08x\n",frames,n,hash))
  end
  if frames==3600 then
    for a=0x5000,0x5bff do
      local t=reads[a]
      if t then
        local values={};for v in pairs(t[3]) do values[#values+1]=v end;table.sort(values)
        summary:write(string.format("READ %04x %d %d %s\n",a,t[1],t[2],table.concat(values,",")))
      end
    end
    summary:write(string.format("PRODUCT %d %d\n",product[0x5205] or 0,product[0x5206] or 0))
    summary:write("END 3600\n");summary:close();bus:close();emu.stop(0)
  end
end,emu.eventType.endFrame)
