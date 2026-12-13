-- SPDX-License-Identifier: MIT
local side=assert(loadfile(BASE.."side.lua"))(BASE)
local observe=assert(loadfile(BASE.."verify.lua"))(BASE,MODE,nil,true,true,true)
local file=assert(io.open(BASE.."frames.bin","rb"))
local events=assert(io.open(BASE.."events","w"))
local bus=assert(io.open(BASE.."packets","w"))
local mt,cb=emu.memType,emu.callbackType
local function clock() return emu.getState().masterClock end
local function read(a) return emu.read(a,mt.snesWorkRam) end
local function fill(a,bytes,mem)
 for i=1,#bytes do emu.write(a+i-1,bytes:byte(i),mem) end
end
local base={[1]=905,[0]=906}
local expected,front,frames=nil,nil,0
local recovery_source=assert(io.open(BASE.."reacquire.bin","rb"))
local g,bank,start,release,scan_end,shown,line,fault,live,recover
local queue,head,ack,credit,seq={},nil,{},0,0
local aperture_reads=0
local poll_file=POLL_TRACE and assert(io.open(BASE.."ready-events","w"))
local first_poll,n_polls
local count,cycles,records,stop_latched,closed,data_payload,e0,first_send,done
local function ticks(n) return math.ceil(n*8*21477272/2625000) end
local calendar = INPUT_CALENDAR and assert(loadfile(BASE.."input_calendar.lua"))(BASE,ticks) or nil
local function push(op,offset,data,total,previous)
 local id=string.pack("<BBI2I2I2I2I2I2I2",op,2,seq,g,previous or g-2,g,offset,#data,total)
 seq=(seq+1)%65536
 queue[#queue+1]=id..data
end
local function offer(after)
 assert(not head and #queue==0)
 credit=math.max(credit,after)
end
local function delta()
 offer(release)
 if base[bank]~=g-2 then return end
 if DIRECT then
  push(2,0,"",count);data_payload=#records
 else
 for n=0,math.max(count-1,0),40 do
  local part=records:sub(n*6+1,(n+40)*6)
  if MODE=="packet" and fault and n==0 then part=part:sub(1,5)..string.char(part:byte(6)~1)..part:sub(7) end
  push(2,n,part,count);data_payload=data_payload+#part
 end
 end
 push(3,4096,"",0);push(7,4096,"",0)
end
local function full()
 head=nil;queue={};ack={};credit=clock()
 -- A new complete capture is required for recovery. Charge two full reads
 -- for each image; their source bytes come from the separate recovery record.
 credit=credit+math.ceil(2*(ROW_TICKS and ROW_TICKS[g] or cycles)*21477272/84000000)
 for j=1,2 do
  local chunks={}
  for step=0,63 do
   local k=j==1 and step or 63-step
   recovery_source:seek("set",(g-905)*4096+k*64)
   chunks[k+1]=assert(recovery_source:read(64))
  end
  local s=table.concat(chunks);assert(#s==4096)

  for i=1,4096,192 do push(2,i-1,s:sub(i,i+191),0) end
  push(7,4096,"",0)
 end
 push(3,4096,"",0);push(7,4096,"",0)
end
local function bind(t,a,b,fn)
 emu.addMemoryCallback(function(...)
  if done then return end
  local ok,result=pcall(fn,...)
  if ok then return result end
  done=true
  local f=assert(io.open(BASE.."error","w"));f:write(tostring(g)," ",tostring(result));f:close();emu.stop(1)
 end,t,a,b)
end
for i=905,906 do
 local a=file:read(4096);local b=file:read(4096);assert(a==b)
 local k=(i%2)*4096
 fill(65536+k,a,mt.snesWorkRam);fill(65536+k+8192,b,mt.snesWorkRam)
 fill(i%2==0 and 0x8000 or 0xc000,a,mt.snesVideoRam)
 front=a;observe.retire(i,3)
end
bind(cb.exec,ENTRY,ENTRY,function()
 g=907+frames;bank=g%2
 cycles,count=string.unpack("<I2I2",file:read(4))
 records=assert(file:read(6*count));local main=file:read(4096);local ref=file:read(4096)
 expected=main;assert(main==ref)
 local left,right=false,false
 for i=1,count do local a=string.unpack("<I2",records,6*i-5);if a<2048 then left=true else right=true end end
 assert(not head and #queue==0)
 observe.frame(g,bank,string.char(1,left and 9 or 8,right and 9 or 8),expected,count>0)
 aperture_reads=0;release=nil;first_send=nil;shown=nil;e0=nil;closed=false;live=true;recover=false;stop_latched=false;data_payload=0
 fault=((MODE=="packet" or MODE=="overflow" or MODE=="identity") and frames==3) or observe.recover()
 side.frame(g);emu.write(0x4e,225-LEAD,mt.snesWorkRam)
end)
local final_packet
if REENTRY_CLOCKS and REENTRY_CLOCKS>0 then
 bind(cb.read,0x6067,0x6067,function()
  return not final_packet and 1 or (clock()-final_packet>=REENTRY_CLOCKS and 1 or 0)
 end)
end
bind(cb.read,0x6068,0x6068,function()
 start=clock()
 first_poll=nil;n_polls=0
 if calendar then
  local front,tile_origin=calendar.receive(g,start)
  side.started(tile_origin)
  scan_end=front
 else
  side.started(start)
  scan_end=start+math.ceil((ROW_TICKS and ROW_TICKS[g] or ((CART_TICKS or 0)>0 and CART_TICKS or cycles))*21477272/84000000)
 end
 return 1
end)
bind(cb.read,0x6069,0x6069,function()
 local t=clock()
 if poll_file then
  first_poll=first_poll or t;n_polls=n_polls+1
  if t>=scan_end then
   poll_file:write(table.concat({g,start,scan_end,first_poll,t,n_polls},' '),"\n")
   poll_file:flush()
  end
 end
 return t>=scan_end and 1 or 0
end)
bind(cb.write,0x606a,0x606a,function()
 release=clock();assert(release>=scan_end); if (CART_TICKS or 0)==0 then assert(release-start<35102) end
 delta()
 if MODE=="prior" and fault then
  local left=false
  for i=1,count do if string.unpack("<I2",records,6*i-5)<2048 then left=true end end
  local a=65536+bank*4096+(left and 2048 or 0)+1535;emu.write(a,read(a)~1,mt.snesWorkRam)
 end
end)
if DMA_TRACE then assert(loadfile(BASE.."dma.lua"))(BASE,function()return g end,bind,POLL_TRACE) end
local restored=0
local seeded=0
local full_confirmed
if ROW_TICKS then
 bind(cb.write,0x413000,0x413fff,function(a,v)
  assert(recover and a==0x413000+seeded and v==expected:byte(seeded+1),"cold WRAM seed")
  seeded=seeded+1
 end)
end
if (CART_TICKS or 0)>0 then
 bind(cb.write,0x412000,0x412fff,function(a,v)
  assert(recover and a==0x412000+restored and v==expected:byte(restored+1),"cold VRAM verification")
  restored=restored+1
 end)
 bind(cb.read,0x410406,0x410406,function() assert(restored==4096 and (not ROW_TICKS or seeded==4096));full_confirmed=g;restored=0;seeded=0;return 1 end)
end
bind(cb.read,0x410400,0x410405,function(a)
 assert(DIRECT and release and head and not recover and clock()>=credit)
 local last=base[bank] or 65535
 local owner=(MODE=="identity" and fault) and g-2 or g
 return string.pack("<BBI2I2",(MODE=="overflow" and fault) and 2 or 1,count,owner,last):byte(a-0x410400+1)
end)
bind(cb.read,0x410000,0x4103ff,function(a)
 assert(DIRECT and release and head and head:byte(1)==2 and not recover and clock()>=credit)
 local lane={0,1,256,257,512,768,768}
 local step=aperture_reads%7+1
 assert(a==0x410000+(aperture_reads//7)*2+lane[step],"journal read order")
 local plane=(a>>8)&3;local i=(a&255)>>1
 assert(i<count)
 local at=6*i+1+(plane%2)*3
 aperture_reads=aperture_reads+1
 if plane<2 then return records:byte(at+(a&1)) end
 local val=records:byte(at+2)
 if MODE=="packet" and fault and plane==3 and i==0 then return val~1 end
 return val
end)
bind(cb.read,0x6000,0x6000,function()
 assert(release)
 if not head then
  head=assert(table.remove(queue,1),"empty FIFO");ack={};first_send=first_send or credit
  credit=credit+ticks(#head+3)
 end
 return clock()>=credit and 1 or 0
end)
bind(cb.read,0x6001,0x6001,function() return (stop_latched or (MODE=="stop" and fault and not recover)) and 128 or 0 end)
bind(cb.read,0x400000,0x4000ff,function(a) if head and clock()>=credit then return head:byte(a-0x400000+1) end end)
bind(cb.write,0x6010,0x601b,function(a,v) ack[a-0x6010+1]=v end)
bind(cb.write,0x601c,0x601c,function(_,v)
 assert(v==165 and head and clock()>=credit)
 assert(string.char(table.unpack(ack))==string.char(head:byte(1)==3 and 1 or 0)..head:sub(1,1)..head:sub(3,10)..string.char(101,154))
 bus:write(g," ",head:byte(1)," ",#head-16," ",clock(),"\n")
 if calendar and head:byte(1)==2 then calendar.map_return(clock(),recover) end
 if calendar and (head:byte(1)==3 or head:byte(1)==7) then calendar.output_return(head:byte(1),clock()) end
 credit=clock()+ticks(20)
 if DIRECT and not recover and head:byte(1)==2 then assert(aperture_reads==7*count) end
 observe.retire(g,head:byte(1))
 if head:byte(1)==3 then assert(shown);e0=credit;closed=true end
 if head:byte(1)==7 and closed then final_packet=clock() end
 head=nil
end)
local tail_armed,tail_stopped,tail_cold=false,false,0
if MODE=="stop_last_oam" then
 local port,size_lo,size_hi
 bind(cb.write,0x4341,0x4341,function(_,v)port=v end)
 bind(cb.write,0x4345,0x4345,function(_,v)size_lo=v end)
 bind(cb.write,0x4346,0x4346,function(_,v)size_hi=v end)
 bind(cb.write,0x2103,0x2103,function()
  if g==974 and not recover and port==4 and size_lo==62 and size_hi==0 then
   assert(not tail_stopped and not tail_armed)
   tail_armed=true
  end
 end)
 bind(cb.write,0x420b,0x420b,function()assert(not tail_stopped or recover or g~=974,"DMA after STOP")end)
 bind(cb.write,0x2104,0x2104,function()assert(not tail_stopped or recover or g~=974,"OAM after STOP")end)
end
bind(cb.read,0x6060,0x6060,function()
 if tail_armed then
  assert(g==974 and not recover and not shown and live)
  tail_armed=false;tail_stopped=true;live=false;stop_latched=true
 end
 return live and 1 or 0
end)
if MODE=="stopside" then
 bind(cb.write,0x4344,0x4344,function() if observe.stop_pending() then live=false;stop_latched=true end end)
end
bind(cb.write,0x606b,0x606b,function()
 assert(not recover and not shown);recover=true
 if stop_latched or (MODE=="stop" and fault) then base[0]=nil;base[1]=nil end
 stop_latched=false;live=true;observe.cancel();full()
end)
bind(cb.write,0x2107,0x2107,function(_,v)
 assert(v==(bank==0 and 0x40 or 0x60) and not shown)
 if MODE=="stop_last_oam" and g>=974 then
  assert(tail_stopped and not tail_armed and recover and full_confirmed==g)
  tail_cold=tail_cold+1
  if g==975 then assert(tail_cold==2) end
 end
 local own=(bank==0 and 0x8000 or 0xc000);local other=(bank==0 and 0xc000 or 0x8000)
 for i=1,4096 do
  assert(emu.read(own+i-1,mt.snesVideoRam)==expected:byte(i),"target VRAM "..i)
  assert(emu.read(other+i-1,mt.snesVideoRam)==front:byte(i),"front VRAM "..i)
  assert(read(65535+bank*4096+i)==expected:byte(i) and read(73727+bank*4096+i)==expected:byte(i),"WRAM "..i)
 end
 side.check();line=emu.getState()["ppu.scanline"];assert(line>=225 and line<=246);shown=clock()
end)
bind(cb.write,0x6062,0x6062,function(_,v)
 assert(v==1 and shown and closed and clock()>=e0 and not head and #queue==0)
 observe.ack();base[bank]=g;front=expected
 events:write(g," ",start," ",shown," ",clock()," ",line," ",release-start," ",scan_end-start," ",data_payload," ",recover and 1 or 0," ",e0," ",aperture_reads,"\n")
 if calendar then calendar.retire(shown,clock(),recover) end
 events:flush();frames=frames+1
 if frames==69 then observe.finish();events:close();bus:close();done=true;emu.stop(0) end
end)
