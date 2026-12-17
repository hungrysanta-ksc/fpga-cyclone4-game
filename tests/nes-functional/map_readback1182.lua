-- SPDX-License-Identifier: MIT
-- Receiver side of the comparator aperture. Persist actual reverse-DMA bus
-- bytes for replay on the clocked RTL, independently of the expected image.
local root,mode,feedback,board,side,external_receipts=...
local stage,loaded,base_bytes,base_match
local bus=board and assert(io.open(root.."board_bus.txt","w"))
local function event(kind,addr,value)
 if bus then bus:write(kind," ",addr," ",value,"\n") end
end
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
 event(0,0x606c,v)
 if board and v==0 then stage=0;loaded=0;base_bytes=0;base_match=true;return end
 if board and v>=32 and v<=35 then assert(stage==0 and v==32+bank*2+half-1);stage=1;return end
 if board and v==17 then assert(stage==1 and loaded==1536);stage=2;return end
 if board and v==18 then assert(stage==2);stage=3;return end
 if board then assert(stage==4) end
 assert(armed and not active and v==half)
 active=true;match=true;got=0
 log:write("BEGIN ",g," ",bank," ",half,"\n")
end)
if board then
 bind(wr,0x406800,0x406dff,function(a,v)
  event(0,a,v)
  assert(stage==1 and a==0x406800+loaded and v==expected:byte((half-1)*2048+loaded+1))
  loaded=loaded+1
 end)
 bind(wr,0x407000,0x4075ff,function(a,v)
  event(0,a,v)
  assert(stage==3 and a==0x407000+base_bytes)
  if v~=expected:byte((half-1)*2048+base_bytes+1) then base_match=false end
  base_bytes=base_bytes+1
 end)
end
bind(wr,0x406000,0x4065ff,function(a,v)
 event(0,a,v)
 assert(active and a==0x406000+got)
 local index=(half-1)*2048+got
 if v~=expected:byte(index+1) then match=false end
 if got==0 then first_tick=emu.getState().masterClock end
 if got==1535 then last_tick=emu.getState().masterClock end
 got=got+1
 log:write(string.format("%02x",v))
end)
bind(rd,0x606d,0x606d,function()
 if board and stage==3 then assert(base_bytes==1536);stage=4;event(1,0x606d,base_match and 3 or 2);return base_match and 3 or 2 end
 assert(active and got==1536)
 read_slack=emu.getState().masterClock-last_tick
 assert(read_slack*84000000>=2*21477272)
 local result=match and not (bad and mode=="stop")
 if bad and mode=="stop" then event(3,0,0) end
 event(1,0x606d,result and 1 or 2)
 log:write("\nEND ",result and 1 or 0,"\n")
 active=false;armed=false
 if feedback then assert(feedback[g]~=nil);return feedback[g] end
 return result and 1 or 2
end)
bind(wr,0x2116,0x2116,function(_,v) low=v end)
bind(wr,0x2117,0x2117,function(_,v) address=(v*256+low)*2 end)
for p=0,1 do
 bind(wr,0x2118+p,0x2118+p,function()
  if detailed and (not side or (address>=0x8000 and address<0x9000) or (address>=0xc000 and address<0xd000)) then
   local offset=address-(bank==0 and 0x8000 or 0xc000)
   assert(offset>=(2-half)*2048 and offset<(2-half)*2048+1536,"write outside changed area")
   writes=writes+1
  end
  if p==1 and address then address=address+2 end
 end)
end
return {
 frame=function(gen,target,head,new,eligible)
  if not external_receipts then
   if gen==907 then event(2,905,3);event(2,906,3) end
   event(2,gen,1)
  end
  g=gen;bank=target;expected=new;active=false;bad=false
  half=head:byte(2)==8 and 1 or head:byte(3)==8 and 2 or 0
  armed=eligible and half>0;detailed=armed;writes=0
  if armed then
   hits=hits+1
   if (mode=="vram" or mode=="stop" or mode=="stale" or mode=="prior" or mode=="stopside") and hits==1 then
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
 stop_pending=function() if detailed and bad and mode=="stopside" then event(3,0,0);return true end end,
 stale=function() return bad and mode=="stale" end,
 recover=function() return bad end,
 retire=function(gen,op) event(2,gen,op) end,
 ack=function() if not external_receipts then event(2,g,3) end;if detailed then counts:write(g," ",got," ",writes," ",last_tick-first_tick," ",read_slack,"\n") end end,
 finish=function() log:close();counts:close();if bus then bus:close() end end
}
