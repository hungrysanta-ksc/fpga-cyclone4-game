-- SPDX-License-Identifier: MIT
local f=assert(io.open(BASE.."pages.bin","rb"))
local out=assert(io.open(BASE.."events","w"))
local mt=emu.memType
local finished=false
local g,live,route=906,true,false
local seed={f:read(4096),f:read(4096)}
local bank_images={[0]=seed[2],[1]=seed[1]}
local front=seed[2]
local resident={[0]=906,[1]=905}
local corrupt,interrupt=false,false
local faults=0
local port,notbefore,released,cycles
local side=SIDE and assert(loadfile(BASE.."side.lua"))(BASE)
local source=LIVE_MAP and assert(loadfile(BASE.."source.lua"))(BASE)
local observe=nil
local expected,bank,opened,selected,start,shown,line,reason,nchecks,attempt
local function put(a,v) emu.write(a,v&255,mt.snesWorkRam) end
local function word(a,v) put(a,v);put(a+1,v>>8) end
local function load(mem,a,s) for j=1,#s do emu.write(a+j-1,s:byte(j),mem) end end
local function clocks() return emu.getState().masterClock end
local function bind(typ,a,fn)
 emu.addMemoryCallback(function(...)
  if finished then return end
  local ok,v=pcall(fn,...)
  if ok then return v end
  local err=io.open(BASE.."error","w");err:write(g," ",tostring(v));err:close();emu.stop(1)
 end,typ,a,a)
end
if EMPTY then observe=assert(loadfile(BASE.."verify.lua"))(BASE,MODE,FEEDBACK,BOARD,SIDE) end
local rd,wr,ex=emu.callbackType.read,emu.callbackType.write,emu.callbackType.exec
bind(ex,ENTRY,function()
 if g==906 then
  load(mt.snesVideoRam,0xc000,seed[1]);load(mt.snesVideoRam,0x8000,seed[2])
 end
 g=g+1;bank=g%2;opened=0;route=false;live=true;nchecks=0;attempt=0
 cycles=string.unpack("<I2",f:read(2));port={};released=nil
 local head=assert(f:read(3));local tail=head:byte(1)
 reason=(tail==1 and head:byte(2)>0 and head:byte(3)>0) and 1 or 0
 for j,h in ipairs({0x800,0xb00}) do
  local n=head:byte(j+1)
  word(0x3e+2*j,n)
  if n>0 then
   for copy=0,1 do
    local bytes=f:read(n);for k=1,n do port[(j-1)*512+copy*256+k-1]=bytes:byte(k) end
   end
  end
 end
 if EMPTY and head:byte(2)==8 and head:byte(3)==8 then reason=0 end
 corrupt=FAULTS and faults==0 and reason==1 and head:byte(2)>8
 interrupt=FAULTS and faults==1 and reason==1 and head:byte(2)>8
 if corrupt then port[264]=port[264]~1 end
 expected=assert(f:read(4096))
 if side then side.frame(g) end
 if observe then
  observe.frame(g,bank,head,expected,reason==1)
  if observe.stale() then
   -- Damage both copies identically; only the retained base identity catches this.
   local area=head:byte(2)==8 and 0 or 512
   port[area+2]=port[area+2]~2;port[area+258]=port[area+258]~2
  end
 end
 if source then source.frame(g,bank,expected,bank_images[bank],MODE=="prior" and observe and observe.recover()) end
 if BOARD and not source then
  load(mt.snesWorkRam,0x6000,bank_images[bank])
  if MODE=="prior" and observe.recover() then
   local at=0x6000+(head:byte(2)==8 and 0 or 2048)+1535
   put(at,emu.read(at,mt.snesWorkRam)~1)
  end
 end
 if not source then load(mt.snesWorkRam,0x4000,expected) end;load(mt.snesWorkRam,0x5000,expected)
 word(0x44,resident[bank]);word(0x46,g);put(0x48,bank);put(0x49,tail)
 word(0x4a,bank*32768);word(0x4c,bank==0 and 0x4000 or 0x6000)
 put(0x4e,225-LEAD);selected=0;shown=0;line=-1
end)
bind(rd,0x6068,function()
 start=clocks();if source then source.start(start) end;if side then side.started(start) end;notbefore=start+math.ceil(cycles*21477272/84000000);return 1
end)
emu.addMemoryCallback(function(a) return port[a-0x400800] end,rd,0x400800,0x400bff)
bind(rd,0x6069,function() return clocks()>=notbefore and 1 or 0 end)
bind(wr,0x606a,function() released=clocks();if source then source.check(false) end end)
if SIDE and MODE=="stopside" then
 bind(wr,0x4344,function() if observe.stop_pending() then live=false end end)
end
bind(rd,0x6060,function()
 nchecks=nchecks+1
 if interrupt and not route and opened==2 then live=false end
 return live and 1 or 0
end)
bind(wr,0x606b,function() if source and reason==1 then source.poison() end;if observe then observe.cancel() end;released=released or clocks();route=true;attempt=attempt+1;assert(attempt==1);live=true end)
bind(wr,0x2116,function() opened=opened+1 end)
bind(wr,0x2107,function(_,v)
 assert(v==(bank==0 and 0x40 or 0x60))
 local base=bank==0 and 0x8000 or 0xc000
 local other=bank==0 and 0xc000 or 0x8000
 for k=0,4095 do
  if emu.read(base+k,mt.snesVideoRam)~=expected:byte(k+1) then error("VRAM mismatch byte "..k) end
  if emu.read(other+k,mt.snesVideoRam)~=front:byte(k+1) then error("front changed "..k) end
 end
 if source then source.check(true) end
 if side then side.check() end
 shown=clocks();line=emu.getState()["ppu.scanline"];selected=selected+1
 assert(line>=225 and line<=246,"public line "..line)
end)
bind(wr,0x6062,function(_,v)
 assert(v==1 and selected==1 and route==(reason==0 or corrupt or interrupt or (observe and observe.recover()) or false) and nchecks>=2)
 assert(released and released>=notbefore and (source or released-start<35102),"collector receipt deadline")
 out:write(g," ",start," ",shown," ",clocks()," ",line," ",opened," ",route and 1 or 0," ",released-start,"\n")
 if corrupt or interrupt then faults=faults+1 end
 if g==975 and FAULTS then assert(faults==2) end
 if observe then observe.ack() end
 if BOARD or source then bank_images[bank]=expected end
 out:flush();resident[bank]=g;front=expected
 if g==975 and observe then observe.finish() end
 if g==975 then if source then source.finish() end;finished=true;out:close();f:close();emu.stop(0) end
end)
