-- Run the packaged consumer from reset and measure its next queue read after
-- an actual displayed packet. Only the cartridge queue and its tile apertures
-- are substituted. The SNES CPU, PPU registers, DMA, and beam run in Mesen.
local stream=assert(io.open(BASE.."/packets","r"))
local log=assert(io.open(BASE.."/events","w"))
local trace=assert(io.open(BASE.."/post-ack","w"))
local finish,packet,tile,ack,waiting,generation
local reads,index,polls,probes,beam=0,0,0,0,0
local function event(which,...)
  local s=emu.getState()
  log:write(table.concat({which,s.masterClock,s["ppu.scanline"],...}," "),"\n");log:flush()
end
local function cb(op,lo,hi,fn)
  emu.addMemoryCallback(function(...)
    if finish then return end
    local ok,val=pcall(fn,...)
    if ok then return val end
    finish=true;event("error",tostring(val));emu.stop(1)
  end,op,lo,hi)
end
local function hex(s)
  return (s:gsub("..",function(p)return string.char(tonumber(p,16))end))
end
local function p(offset)return packet:byte(1+offset)end
local r,w=emu.callbackType.read,emu.callbackType.write
cb(r,0x4218,0x4219,function()return 0 end)
cb(r,0x2137,0x2137,function() if waiting then beam=beam+1 end end)
cb(r,0x6068,0x6069,function()probes=probes+1;return 0 end)
cb(r,0x6000,0x6005,function(a)
  if a==0x6000 then
    polls=polls+1
    if polls==1 then event("boot_poll")end
    if waiting then
      event("next_poll",generation,beam,probes)
      trace:flush()
      waiting=false;beam=0
      if generation==LAST then finish=true;emu.stop(0);return 0 end
    end
    if not packet then
      local h,d=stream:read("*l","*l");assert(h and d,"missing packet")
      packet,tile,ack=hex(h),hex(d),{};reads=0;index=index+1
    end
    return 1
  end
  if a==0x6004 then return #packet&255 end
  if a==0x6005 then return #packet>>8 end
  return 0
end)
local function instruction(a)
  if waiting then
    local s=emu.getState()
    trace:write(generation," ",s.masterClock," ",string.format("%06x",a),"\n")
  end
end
cb(emu.callbackType.exec,0x7e2000,0x7e3fff,instruction)
cb(emu.callbackType.exec,0x008000,0x009bff,instruction)
cb(r,0x400000,0x4000ff,function(a)return assert(p(a-0x400000))end)
cb(r,0x6040,0x604b,function(a)
  local d={1,p(1),p(14),p(15),p(10),p(11),p(8),p(9),p(16),p(17),p(18),p(19)}
  return d[1+a-0x6040]
end)
cb(r,0x400800,0x400fff,function(a)
  assert(a-0x400800==reads and reads<#tile,"tile length/order")
  reads=reads+1;return tile:byte(reads)
end)
cb(w,0x6010,0x601c,function(a,v)
  if a~=0x601c then ack[a-0x6010+1]=v;return end
  assert(v==165 and #ack==12 and ack[2]==p(0) and ack[11]==101 and ack[12]==154,"ACK identity")
  for k=2,9 do assert(ack[k+1]==p(k),"ACK identity field")end
  assert(ack[1]<224,("rejected packet %d op %d status %02x"):format(index,p(0),ack[1]))
  if p(0)==7 then assert(#tile==reads)end
  if p(0)==3 then
    assert(ack[1]==1,"unpublished SEAL")
    generation=p(8)+256*p(9);event("final",generation);waiting=true
  end
  packet=nil
end)
