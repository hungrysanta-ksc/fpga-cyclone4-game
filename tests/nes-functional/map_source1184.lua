-- SPDX-License-Identifier: MIT
-- Only the packet FIFO supplies map bytes. The Lua RAM reads below are oracles.
local base=...
local f=assert(io.open(base.."source.bin","rb"))
local log=assert(io.open(base.."source.txt","w"))
local mt=emu.memType
local rd,wr=emu.callbackType.read,emu.callbackType.write
local function now() return emu.getState().masterClock end
local function byte(a) return emu.read(a,mt.snesWorkRam) end
local function word(a) return byte(a)+256*byte(a+1) end
local finished=false
local function bind(typ,a,b,fn)
 emu.addMemoryCallback(function(...)
  if finished then return end
  local ok,v=pcall(fn,...)
  if ok then return v end
  local err=assert(io.open(base.."error","w"));err:write(tostring(v));err:close();emu.stop(1)
 end,typ,a,b)
end
local header,body,ready,credited,at,gen,count,seq,ack
local FRAME,REF,BANK,OLD,inject
local schedule_start=0
local cold=assert(io.open(base.."cold.bin","rb"))
local poisoned,full,full_at=false,nil,0
local closing=0
local wire=assert(io.open(base.."source_wire.txt","w"))
local function ticks(bytes) return math.ceil(bytes*8*21477272/2625000) end
local function next_packet(t)
 if count==nil and closing==0 then
  gen=(gen or 904)+1
  count=string.unpack("<I2",assert(f:read(2)))
  if poisoned then
   for j=1,count do local _,n=string.unpack("<I2I2",f:read(4));assert(#f:read(n)==n) end
   cold:seek("set",(gen-905)*4096);full=assert(cold:read(4096));full_at=0
   count=22;poisoned=false
  else full=nil end
 end
 local size,offset,op=0,4096,7
 if closing~=0 then
  op=closing==1 and 3 or 7;body=""
 elseif count>0 then
  if full then
   offset=full_at;size=math.min(192,4096-offset);body=full:sub(offset+1,offset+size);full_at=offset+size
  else offset,size=string.unpack("<I2I2",f:read(4));body=f:read(size) end
  op=2
 else body="" end
 header=string.pack("<BBI2I4I2I2I2I2",op,2,seq or 0,gen,gen,offset,size,0)
 wire:write((header..body):gsub(".",function(c) return string.format("%02x",c:byte()) end),"\n")
 ack={};ready=t+ticks(3+#header+#body);at=t
end
bind(rd,0x6001,0x6001,function() return 0 end)
bind(rd,0x6000,0x6000,function()
 if not header then next_packet(math.max(credited or 0,schedule_start)) end
 return now()>=ready and 1 or 0
end)
bind(rd,0x400000,0x4000ff,function(a)
 if not header or now()<ready then return end
 return (header..body):byte(a-0x400000+1)
end)
bind(wr,0x6010,0x601b,function(a,v) ack[a-0x6010+1]=v end)
bind(wr,0x601c,0x601c,function(_,v)
 assert(v==165 and string.char(table.unpack(ack))==string.char(header:byte(1)==3 and 1 or 0)..header:sub(1,1)..header:sub(3,10)..string.char(101,154))
 local n=#body
 log:write(gen," ",seq or 0," ",n," ",at," ",ready," ",now(),"\n")
 credited=now()+ticks(20);seq=(1+(seq or 0))%65536
 header=nil
 if closing==1 then closing=2 elseif closing==2 then closing=0;count=nil
 elseif count==0 then closing=1 else count=count-1 end
end)
return {
 poison=function() poisoned=true end,
 finish=function() finished=true;log:flush();wire:close() end,
 frame=function(g,b,e,old,corrupt)
  FRAME=g;BANK=b;REF=e;OLD=old;inject=corrupt
 end,
 start=function(t) schedule_start=t end,
 check=function(show)
  local pending=word(0x60);local prior=word(0x62+2*BANK)
  assert(pending~=prior and gen==FRAME)
  for i=0,4095 do
   assert(byte(65536+pending+i)==REF:byte(i+1),"pending WRAM "..FRAME.." "..i)
   if not inject then assert(byte(65536+prior+i)==OLD:byte(i+1),"prior WRAM "..FRAME.." "..i) end
  end
  if inject and not show then
   local a=65536+prior+(word(0x40)==8 and 0 or 2048)+1535
   emu.write(a,byte(a)~1,mt.snesWorkRam)
  end
  if show then log:flush() end
 end
}
