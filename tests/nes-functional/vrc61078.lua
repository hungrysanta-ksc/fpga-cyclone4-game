-- Replay an input route and record the VRC6a registers the program actually uses.
local bus=assert(io.open(@BUS@,"w"))
local summary=assert(io.open(@OUT@,"w"))
local frames=0
emu.addMemoryCallback(function(a,v)
 bus:write(string.format("0 %04x %02x\n",a,v))
end,emu.callbackType.write,0x8000,0xffff)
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
 summary:write("END 3600\n");bus:close();summary:close();emu.stop(0) end
end,emu.eventType.endFrame)
