-- SPDX-License-Identifier: MIT
-- Only supply bytes and check the bus. WRAM and ACKs belong to the CPU.
local base,bind,now=...
local f=assert(io.open(base.."queue.bin","rb"))
local log=assert(io.open(base.."queue.log","w"))
local first=string.unpack("<I4",f:read(4))
local g,ready,packet,expect,n,sent,reads
local function record(op,a,v)
 log:write(table.concat({g,now(),op,a,v}," "),"\n")
 return v
end
bind(emu.callbackType.read,0x6000,0x6005,function(a)
 local value=({[0x6000]=now()>=ready and 1 or 0,[0x6001]=0,[0x6004]=37,[0x6005]=0})[a]
 assert(value and not sent)
 return record(1,a,value)
end)
bind(emu.callbackType.read,0x400000,0x400024,function(a)
 assert(now()>=ready and not sent)
 reads=reads+1
 return record(1,a,packet:byte(a-0x400000+1))
end)
bind(emu.callbackType.write,0x6010,0x601c,function(a,v)
 assert(not sent and a==0x6010+n)
 record(2,a,v)
 if n<12 then
  assert(v==expect:byte(n+1))
 else
  assert(v==0xa5 and reads==74)
  for i=1,37 do
   assert(emu.read(0xfff+i,emu.memType.snesWorkRam)==packet:byte(i),"queue WRAM")
  end
  sent=true
  log:flush()
 end
 n=n+1
end)
return {
 first=first,
 begin=function(gen)
  g=gen
  ready=string.unpack("<I4",f:read(4))
  packet=f:read(37)
  expect=f:read(12)
  n=0;sent=false;reads=0
 end,
 check=function() assert(sent and n==13) end
}
