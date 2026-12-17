-- 1160/1275 SNES cartridge bus. Master ticks determine which queue writes are visible.
-- Exclude random power-up bytes in untouched VRAM from the A/B comparison.
for i=0,65535 do emu.write(i,0xa5,emu.memType.snesVideoRam) end
local cmds=assert(io.open(@CMD@,'rb'))
local replies=assert(io.open(@RESP@,'wb'))
local seq,deadline,op,data,bulk
local function receive()
 local line=assert(cmds:read('*l'))
 seq,deadline,op,data,bulk=line:match('^(%d+) (%d+) (%w+) (%x*) (%x*)$')
 deadline=tonumber(deadline)
end
local function unpackhex(s)
 return (s:gsub('..',function(x)return string.char(tonumber(x,16))end))
end
local function hex(s)
 return (s:gsub('.',function(x)return string.format('%02x',x:byte())end))
end
local queue,events,ack,token={},{},{},{}
local packet,tile,reads,claimed
local function record(st,key,arg)
 events[#events+1]=table.concat({st.masterClock,st.frameCount,st['ppu.scanline'],key,arg},',')
end
receive()
local function fingerprint(mem,len)
 local h=2166136261
 for i=0,len-1 do h=((h ~ emu.read(i,mem))*16777619)&0xffffffff end
 return string.format('%08x',h)
end
local done=false
local function sync(st)
 if done then return end
 while deadline<=st.masterClock do
  if op=='PUSH' then
   assert(#queue<4)
   table.insert(queue,{unpackhex(data),unpackhex(bulk)})
  elseif op=='END' then
   assert(#queue==0)
   done=true
  else assert(op=='SYNC') end
  replies:write(seq,'|',st.masterClock,'|',table.concat(events,';'),'\n')
  replies:flush()
  events={}
  if done then emu.stop(0);return end
  receive()
 end
end
local function pb(i)return packet:byte(i+1)end
local function pw(i)return pb(i)+256*pb(i+1)end
emu.addMemoryCallback(function(a,v)
 if a==0x6000 then
  local st=emu.getState()
  sync(st)
  if not packet and #queue>0 then
   packet,tile=table.unpack(queue[1])
   reads=0;claimed=false
   record(st,'head',pb(0))
  end
  return packet and 1 or 0
 end
 if a==0x6001 then
  if packet and pb(0)==3 and pw(8)==@STOP@ then
   record(emu.getState(),'stop',pw(8))
   return 128
  end
  return 0
 end
 local n=packet and #packet or 0
 return a==0x6004 and n&255 or n>>8
end,emu.callbackType.read,0x6000,0x6005)
emu.addMemoryCallback(function(a,v)
 assert(packet and a-0x400000<#packet,'packet bounds')
 return pb(a-0x400000)
end,emu.callbackType.read,0x400000,0x4000ff)
emu.addMemoryCallback(function()return 0 end,emu.callbackType.read,0x4218,0x4219)
emu.addMemoryCallback(function(a,v)
 assert(packet and pb(0)==7,'unowned descriptor')
 local d={1,pb(1),pb(14),pb(15),pb(10),pb(11),pb(8),pb(9),pb(16),pb(17),pb(18),pb(19)}
 return d[a-0x6040+1]
end,emu.callbackType.read,0x6040,0x604b)
emu.addMemoryCallback(function(a,v)
 local i=a-0x400800
 assert(tile and i==reads and i<#tile,'tile read order')
 reads=reads+1
 return tile:byte(i+1)
end,emu.callbackType.read,0x400800,0x400fff)
emu.addMemoryCallback(function(a,v)
 if a<0x6050 then token[a-0x604c+1]=v;return end
 assert(v==0xa5 and #token==4 and reads==#tile and not claimed,'bulk receipt')
 for i=1,4 do assert(token[i]==pb(15+i),'bulk token')end
 claimed=true;token={}
 record(emu.getState(),'consume',pw(16)+65536*pw(18))
end,emu.callbackType.write,0x604c,0x6050)
emu.addMemoryCallback(function(a,v)
 if a<0x601c then ack[a-0x6010+1]=v;return end
 assert(v==0xa5 and packet and #ack==12,'unowned ACK')
 for i=2,9 do assert(ack[i+1]==pb(i),'ACK identity')end
 assert(ack[2]==pb(0) and ack[11]==0x65 and ack[12]==0x9a,'ACK signature')
 assert(pb(0)~=7 or claimed,'early bulk ACK')
 if ack[1]==1 then
  local st=emu.getState()
  assert(st['ppu.scanline']>=225 and emu.read(0x1025,emu.memType.snesWorkRam)==3)
  record(st,'ppu',fingerprint(emu.memType.snesVideoRam,65536)..
   fingerprint(emu.memType.snesSpriteRam,544)..fingerprint(emu.memType.snesCgRam,512))
 end
 record(emu.getState(),'ack',hex(string.char(table.unpack(ack))))
 table.remove(queue,1)
 packet=nil;tile=nil;ack={}
end,emu.callbackType.write,0x6010,0x601c)
local n,port,remain=0,0,0
emu.addMemoryCallback(function(a,v)
 assert(v==0xa5 and remain==0,'map DMA progress')
 record(emu.getState(),'progress',v)
end,emu.callbackType.write,0x601d)
emu.addMemoryCallback(function(a,v)
 if a==0x4301 then port=v elseif a==0x4305 then n=v elseif a==0x4306 then n=(n&255)+256*v end
end,emu.callbackType.write,0x4301,0x4306)
emu.addMemoryCallback(function(a,v)
 if v==1 and (port==24 or port==34 or port==4) and n>0 and n<=4096 then
  assert(remain==0,'overlapping DMA')
  remain=n
  record(emu.getState(),'dma',port*65536+n)
 end
end,emu.callbackType.write,0x420b,0x420b)
emu.addMemoryCallback(function(a,v)
 if remain>0 and (a==0x2118 or a==0x2119 or a==0x2122 or a==0x2104) then
  remain=remain-1
  if remain==0 then record(emu.getState(),'enddma',port) end
 end
 if a==0x2100 or a==0x2107 then record(emu.getState(),a==0x2100 and 'brightness' or 'map',v) end
end,emu.callbackType.write,0x2100,0x2122)
emu.addEventCallback(function()sync(emu.getState())end,emu.eventType.endFrame)
