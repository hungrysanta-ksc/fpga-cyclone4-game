-- SPDX-License-Identifier: MIT
-- A compiled-screen replay. No simulated controller, ARM or pixel renderer.
local mt,cb=emu.memType,emu.callbackType
local side=assert(loadfile(BASE.."side.lua"))(BASE)
local f=assert(io.open(BASE.."maps.bin","rb"))
local events=assert(io.open(BASE.."events","w"))
local access=TRACE and assert(io.open(BASE.."access","w"))
local g
local done=false
local function now()return emu.getState().masterClock end
local function bind(kind,a,b,fn)
 emu.addMemoryCallback(function(...)
  if done then return end
  local ok,val=pcall(fn,...)
  if ok and kind==cb.read and a==0x42a000 then ok,val=pcall(side.read,...) end
  if access and ok and ((a>=0x6060 and a<=0x6073) or (a>=0x410000 and a<=0x41040b)) then
   local addr,value=...
   access:write(table.concat({g,now(),kind==cb.read and 1 or 2,addr,kind==cb.read and val or value}," "),"\n")
   if addr==0x6062 then access:flush() end
  end
  if ok then return val end
  done=true
  local log=assert(io.open(BASE.."error","w"));log:write(tostring(val));log:close();emu.stop(1)
 end,kind,a,b)
end
local function fill(mem,addr,bytes)
 for i=1,#bytes do emu.write(addr+i-1,bytes:byte(i),mem) end
end
local function match(mem,addr,bytes)
 for i=1,#bytes do
  assert(emu.read(addr+i-1,mem)==bytes:byte(i),"mismatch at "..(addr+i-1))
 end
end
local function tiles()
 local a={}
 for j=1,string.unpack("<I2",f:read(2)) do
  local addr,n=string.unpack("<I2B",f:read(3))
  a[j]={addr,f:read(n)}
 end
 return a
end
local queue=QUEUE and assert(loadfile(BASE.."queue.lua"))(BASE,bind,now)
local bias=TRACE and 904 or 0
local active=0
local gen={[0]=906,[1]=905}
local prev,old_tiles
for bank=1,0,-1 do
 prev=f:read(4096)
 fill(mt.snesVideoRam,0x8000+bank*0x4000,prev)
 fill(mt.snesWorkRam,0x10000+bank*4096,prev)
 fill(mt.snesWorkRam,0x12000+bank*4096,prev)
 old_tiles=tiles()
 for _,r in ipairs(old_tiles) do fill(mt.snesVideoRam,r[1],r[2]) end
end
local bank,start,scan,n,at,reads,map,data,shown,line,expected,closed,history,confirmed
local ack,first,last,packets,frames={},nil,nil,0,0
bind(cb.exec,ENTRY,ENTRY,function()
 g,bank,scan,n=string.unpack("<I2BI4I2",f:read(9))
 assert(bank~=active and g>gen[active] and n>0 and n<=256)
 history=gen[bank]
 data=f:read(n*6);map=f:read(4096);expected=tiles()
 if queue then queue.begin(g) end
 side.frame(g)
 at=0;reads=0;packets=0;shown=nil;closed=false;ack={};start=nil;confirmed=nil
 first=nil;last=nil
 emu.write(0x4e,225-LEAD,mt.snesWorkRam)
end)
bind(cb.read,0x6060,0x6060,function()return 1 end)
local origin,available,final,produced
local ready=PREFIX and assert(io.open(BASE.."prefix.txt","r"))
bind(cb.read,0x6068,0x6068,function()
 if queue then queue.check() end
 start=now()
 if CADENCE then
  origin=origin or (queue and queue.first or start)
  local seal=origin+(g-907)*CADENCE
  start=PREFIX and seal or math.max(start,seal)
 end
 side.started(math.max(now(),start))
 if PREFIX then
  available=nil;produced={}
  for i=1,n do produced[i]=assert(ready:read("*n")) end
 end
 return 1
end)
bind(cb.read,0x6069,0x6069,function()
 local t=now()-start
 if not PREFIX then return t>=scan and 1 or 0 end
 assert(available==nil and not closed)
 local j=at
 while j<n and produced[j+1]<=t do j=j+1 end
 -- Expose only the checked prefix. The terminal empty descriptor can
 -- retire the last prefix only after the final reverse scan and seal.
 if j==at and t<scan then return 0 end
 available=j-at;final=t>=scan
 assert(not final or j==n)
 return 1
end)
bind(cb.read,0x410400,0x41040b,function(a)
 assert(not closed and (available or now()>=start+scan))
 local desc=string.pack("<I2I2I2I2I2I2",g-bias,history-bias,bank,at,available or math.min(128,n-at),(PREFIX and not final or n-at>128) and 1 or 0)
 return desc:byte(a-0x410400+1)
end)
bind(cb.read,0x410000,0x4103ff,function(a)
 local lane={0,1,256,257,512,768,768}
 local i=reads//7
 assert(not closed and i<(available or math.min(128,n-at)) and a==0x410000+2*i+lane[1+reads%7],"bad record read")
 local plane=(a>>8)&3
 local pos=(at+i)*6+3*(plane%2)+1
 reads=reads+1
 return data:byte(pos+(plane<2 and (a&1) or 2))
end)
bind(cb.write,0x606a,0x606a,function()
 assert(not closed and reads==7*(available or math.min(128,n-at)))
 at=at+reads//7;reads=0;packets=packets+1
 closed=at==n and (not PREFIX or final);available=nil
 if closed then confirmed=now() end
end)
assert(loadfile(BASE.."dma.lua"))(BASE,function()return g end,bind,true)
bind(cb.write,0x420b,0x420b,function(_,v)
 assert(closed and (v==1 or v==16))
 first=first or now();last=now()
end)
bind(cb.write,0x2107,0x2107,function(_,v)
 assert(closed and not shown and v==0x40+bank*0x20)
 shown=now();line=emu.getState()["ppu.scanline"]
 assert(line>=225 and line<=246,"late "..g.." line "..line)
 match(mt.snesVideoRam,0x8000+bank*0x4000,map)
 match(mt.snesVideoRam,0x8000+active*0x4000,prev)
 match(mt.snesWorkRam,0x10000+bank*4096,map)
 match(mt.snesWorkRam,0x12000+bank*4096,map)
 for _,r in ipairs(old_tiles) do match(mt.snesVideoRam,r[1],r[2]) end
 for _,r in ipairs(expected) do match(mt.snesVideoRam,r[1],r[2]) end
 side.check()
end)
bind(cb.write,0x6070,0x6073,function(a,v)ack[a-0x606f]=v end)
bind(cb.write,0x606b,0x606b,function()error("CPU rejected "..g)end)
bind(cb.write,0x6062,0x6062,function()
 assert(shown and now()>shown and string.char(table.unpack(ack))==string.pack("<I2I2",g-bias,bank))
 events:write(table.concat({g,bank,start,confirmed,first,last,shown,now(),line,packets}," "),"\n")
 events:flush()
 gen[bank]=g;active=bank;prev=map;old_tiles=expected;frames=frames+1
 if frames==COUNT then events:close();done=true;emu.stop(0) end
end)
