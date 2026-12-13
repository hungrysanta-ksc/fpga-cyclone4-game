-- SPDX-License-Identifier: MIT
-- Receiver side of the comparator aperture. Persist actual reverse-DMA bus
-- bytes for replay on the clocked RTL, independently of the expected image.
local root,mode,feedback=...
local log=assert(io.open(root.."readback.txt","w"))
local g,bank,half,expected,active,match,got,bad,armed
local hits=0
local low,address,writes,detailed,first_tick,last_tick,read_slack
local counts=assert(io.open(root.."traffic.txt","w"))
local rd,wr=emu.callbackType.read,emu.callbackType.write
local function bind(typ,a,b,fn)
 emu.addMemoryCallback(function(...)
  local ok,r=pcall(fn,...)
  if ok then return r end
  local f=assert(io.open(root.."error","w"))
  f:write(tostring(g)," ",tostring(r));f:close();emu.stop(1)
 end,typ,a,b)
end
bind(wr,0x606c,0x606c,function(_,v)
 assert(armed and not active and v==half)
 active=true;match=true;got=0
 log:write("BEGIN ",g," ",bank," ",half,"\n")
end)
bind(wr,0x406000,0x4065ff,function(a,v)
 assert(active and a==0x406000+got)
 local index=(half-1)*2048+got
 if v~=expected:byte(index+1) then match=false end
 if got==0 then first_tick=emu.getState().masterClock end
 if got==1535 then last_tick=emu.getState().masterClock end
 got=got+1
 log:write(string.format("%02x",v))
end)
bind(rd,0x606d,0x606d,function()
 assert(active and got==1536)
 read_slack=emu.getState().masterClock-last_tick
 assert(read_slack*84000000>=2*21477272)
 local result=match and not (bad and mode=="stop")
 log:write("\nEND ",result and 1 or 0,"\n")
 active=false;armed=false
 if feedback then assert(feedback[g]~=nil);return feedback[g] end
 return result and 1 or 2
end)
bind(wr,0x2116,0x2116,function(_,v) low=v end)
bind(wr,0x2117,0x2117,function(_,v) address=(v*256+low)*2 end)
for p=0,1 do
 bind(wr,0x2118+p,0x2118+p,function()
  if detailed then
   local offset=address-(bank==0 and 0x8000 or 0xc000)
   assert(offset>=(2-half)*2048 and offset<(2-half)*2048+1536,"write outside changed area")
   writes=writes+1
  end
  if p==1 and address then address=address+2 end
 end)
end
return {
 frame=function(gen,target,head,new,eligible)
  g=gen;bank=target;expected=new;active=false;bad=false
  half=head:byte(2)==8 and 1 or head:byte(3)==8 and 2 or 0
  armed=eligible and half>0;detailed=armed;writes=0
  if armed then
   hits=hits+1
   if (mode=="vram" or mode=="stop" or mode=="stale") and hits==1 then
    bad=true
    if mode=="vram" then
     local a=(bank==0 and 0x8000 or 0xc000)+(half-1)*2048+1535
     local t=emu.memType.snesVideoRam
     emu.write(a,emu.read(a,t)~0x80,t)
    end
   end
  end
 end,
 cancel=function() detailed=false end,
 stale=function() return bad and mode=="stale" end,
 recover=function() return bad end,
 ack=function() if detailed then counts:write(g," ",got," ",writes," ",last_tick-first_tick," ",read_slack,"\n") end end,
 finish=function() log:close();counts:close() end
}
