-- SPDX-License-Identifier: MIT
-- One Mesen reset. Keep both maps, WRAM tags, OAM and CGRAM across ACKs.
local ref,i,idx,off,desc,cmd=nil,1,1,0,0,0
local events,times={},{}
local show,line,check,sideat,received,release,dma=-1,-1,-1,-1,0,-1,-1
local function clock() return emu.getState().masterClock end
local function tick() return clock()-ref-PERIOD+LEAD end
local function byte(b,k) return tonumber(b:sub(k*2+1,k*2+2),16) end
local function save(name,s)
 local f=assert(io.open(BASE..name,"wb"));f:write(s);f:close()
end
local rd,wr,exec=emu.callbackType.read,emu.callbackType.write,emu.callbackType.exec
local function bind(typ,a,b,fn)
 emu.addMemoryCallback(function(...)
  local ok,v=pcall(fn,...)
  if ok then return v end
  if not failed then save("fail.txt",tostring(v).." received="..received.." idx="..idx);failed=true end;emu.stop(1)
 end,typ,a,b)
end
local function put(a,v)
 emu.write(a,v&255,emu.memType.snesWorkRam)
 emu.write(a+1,v>>8,emu.memType.snesWorkRam)
end
local function record(a,v,w)
 events[#events+1]=string.format("%d %x %x %d",tick(),a,v,w)
 return v
end
bind(exec,REF,REF,function()
 assert(not ref,"unexpected reset")
 ref=clock()
 for j=1,2 do
  local tag=16+(j-1)*6
  put(tag,953+j);put(tag+2,37);put(tag+4,j-1)
  for k=0,1535 do emu.write(ADDR[j]+k,byte(OLD[j],k),emu.memType.snesVideoRam) end
 end
 for k=0,511 do emu.write(k,byte(PAL,k),emu.memType.snesCgRam) end
 for k=0,543 do emu.write(k,byte(BEFORE,k),emu.memType.snesSpriteRam) end
end)
bind(rd,0x6064,0x6064,function()
 if tick()<SIDE_AT[i] then return 0 end
 sideat=tick();return 1
end)
bind(rd,0x401800,0x4018ff,function(a)
 assert(a==0x401800+received and received<137 and sideat~=-1)
 local v=byte(SIDE[i],received)
 if i==2 and FAULT=="side" and received==136 then v=v~1 end
 received=received+1
 return record(a,v,0)
end)
for g=1,2 do
 if CHECK[g]>0 then bind(exec,CHECK[g],CHECK[g],function()
  assert(received==137);if check==-1 then check=tick() end
 end) end
end
-- Pilot capture seal status, separate from the map receipt.
bind(rd,0x6066,0x6066,function()
 if tick()<(i-1)*PERIOD+APPROVAL[i] then return 0 end
 if i==2 and FAULT=="veto" then return 2 end
 return 1
end)
bind(rd,0x6060,0x6060,function()
 if not ref or tick()<START[i]+50 then return 0 end
 if FAULT=="stop" and i==2 and OPEN==1 then return 0 end
 return 1
end)
bind(rd,0x6040,0x604b,function(a)
 if idx==3 and MAP[i]>0 then
  if tick()<START[i]+MAP[i] then return record(a,0,0) end
  MAP[i]=0;return record(a,1,0)
 end
 assert(a==0x6040+desc and idx<=#HEADS[i],"descriptor order")
 local v=byte(HEADS[i][idx],desc)
 desc=desc+1
 return record(a,v,0)
end)
bind(rd,0x400800,0x400fff,function(a)
 assert(desc==12 and a==0x400800+off and off<#DATA[i][idx]//2,"aperture")
 local v=byte(DATA[i][idx],off)
 if i==2 and idx==3 and ((FAULT=="reference" and off==263) or (FAULT=="data" and off==131)) then v=v~1 end
 off=off+1
 return record(a,v,0)
end)
bind(wr,0x604c,0x6050,function(a,v)
 assert(a==0x604c+cmd and off==#DATA[i][idx]//2)
 assert(v==(cmd==4 and 165 or byte(HEADS[i][idx],8+cmd)))
 record(a,v,1);cmd=cmd+1
 if cmd==5 then
  if idx==3 then release=tick() end
  idx=idx+1;off=0;cmd=0;desc=0
 end
end)
OPEN=0
bind(wr,0x2116,0x2116,function() OPEN=OPEN+1 end)
bind(wr,0x420b,0x420b,function(_,v) if v==2 then dma=tick() end end)
bind(wr,0x2107,0x2107,function(_,v)
 if not ref then return end
 assert(v==32+32*i and show==-1)
 show=tick();line=emu.getState()["ppu.scanline"]
 assert(line>=225 and line<=246,"late display "..line)
end)
bind(wr,0x6062,0x6062,function(_,v)
 local normal=i==1 or FAULT=="ok"
 assert((v==1)==normal and (show>=0)==normal,"ACK "..i.." "..v.." at "..tick())
 local hidden={}
 for k=0,1535 do
  local x=emu.read(ADDR[i]+k,emu.memType.snesVideoRam)
  hidden[k+1]=string.char(x)
  local updated=normal or (FAULT=="stop" and k>=36 and k<38)
  assert(x==byte(updated and NEW[i] or OLD[i],k),"map "..k)
  local other=i==1 and OLD[2] or NEW[1]
  assert(emu.read(ADDR[3-i]+k,emu.memType.snesVideoRam)==byte(other,k),"front "..k)
 end
 if normal then
  assert(idx==#DATA[i]+1 and release>0)
  for j,addr in ipairs(TARGETS[i]) do
   local data=DATA[i][j<3 and j or j+1]
   for k=0,#data//2-1 do assert(emu.read(addr*2+k,emu.memType.snesVideoRam)==byte(data,k),"tile") end
  end
  if CHECK[i]>0 then
   assert(check~=-1 and dma>check and show>dma)
   for k=0,543 do assert(emu.read(k,emu.memType.snesSpriteRam)==byte(OAM[i],k),"oam "..k) end
   for k=0,511 do assert(emu.read(k,emu.memType.snesCgRam)==byte(PAL,k),"palette "..k) end
   for k=0,20 do assert(emu.read((i==1 and 0x1200 or 0x1500)+116+k,emu.memType.snesWorkRam)==byte(SIDE[i],116+k),"scroll") end
  end
 else
  assert(OPEN==(FAULT=="stop" and 1 or 0))
  save("hidden.bin",table.concat(hidden))
 end
 times[i]=table.concat({sideat,check,release,dma,show,line,tick(),OPEN},",")
 if i==1 then
  i=2;idx=1;desc=0;off=0;cmd=0;OPEN=0
  show,line,check,sideat,received,release,dma=-1,-1,-1,-1,0,-1,-1
 else
  save("timing.txt",table.concat(times,"\n"))
  save("access.txt",table.concat(events,"\n").."\n")
  emu.stop(0)
 end
end)
