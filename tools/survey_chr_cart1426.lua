-- SPDX-License-Identifier: MIT
-- In a fully rendered NTSC frame the first 42 pairs belong to pre-render.
-- Count 33 visible BG columns and up to 8 OBJ fetches per scanline.
local out=assert(io.open(@OUT@,"w"))
local m,ct=emu.memType.nesPpuMemory,emu.cpuType.nes
local page,all,bg,obj,objs={},{},{},{},{}
local frames,reads,watch,ctrl,mask=0,0,nil,0,0
local changed,fy,last,raw,masks={},{},{},{},{}
local exceptions,low,ntl,attribute,ntwatch={},0,0,0,nil
local function boundary(reg,v)
 if not watch then return end
 local s=emu.getState()
 local y,x=s['ppu.scanline'],s['ppu.cycle']
 if y<7 or y>=232 then return end
 if reg==5 and (s['ppu.writeToggle'] or s['ppu.xScroll']==(v&7)) then return end
 if x<=257 then raw[y]=true end
 if reg==1 then
  if x>=321 then raw[y+1]=true end
  masks[y+1]=v
 end
end
emu.addMemoryCallback(function() page={} end,emu.callbackType.write,0x8000,0x9fff)
emu.addMemoryCallback(function(a,v)
 local reg=a&7
 if reg==0 then
  if v&0x38~=ctrl&0x38 then boundary(reg,v) end
  ctrl=v
 elseif reg==1 then
  if v~=mask then boundary(reg,v) end
  mask=v
 elseif reg==5 then boundary(reg,v) end
end,emu.callbackType.write,0x2000,0x3fff)
local function nt(a,v)
 if (a&0x3c0)==0x3c0 then
  attribute=(v>>((ntl&2)|((ntl>>4)&4)))&3
 else ntl=a end
end
local function read(a,v)
 local i=reads
 reads=i+1
 local s=(i%84)//2
 local y=(i//84)-(s<32 and 1 or 0)
 if y<8 or y>=232 or s==31 then return end
 if s==40 and i%2==1 then masks[y]=mask end
 local p=page[a>>10]
 if p==nil then
  p=assert(emu.convertAddress(a,m,ct)).address&-1024
  page[a>>10]=p
 end
 local id=(p+(a&1023))>>4
 if s>=32 and s<40 then
  if i%2==1 then objs[y*8+s-32]=id end
 else
  bg[id]=true;all[id]=true
  if i%2==0 then
   low=(id<<3)|(a&7)
  else
   local key=(id<<2)|attribute
   if last[s]~=key then changed[y]=true end
   if s==40 then fy[y]=a&7 end
   if low~=((id<<3)|(a&7)) or fy[y]~=(a&7) then
    exceptions[y]=(exceptions[y] or 0)+1
   end
   last[s]=key
  end
 end
end
local function size(t) local n=0 for _ in pairs(t) do n=n+1 end return n end
emu.addEventCallback(function() local frame=frames;emu.setInput({@INPUT@},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if watch then
  emu.removeMemoryCallback(watch,emu.callbackType.read,0,0x1fff,ct,m)
  emu.removeMemoryCallback(ntwatch,emu.callbackType.read,0x2000,0x2fff,ct,m)
  watch=nil
  local owners,prev,count={},{},0
  local h=(ctrl&32~=0) and 16 or 8
  for i=0,63 do
   local y0=emu.read(4*i,emu.memType.nesSpriteRam)+1
   for y=math.max(8,y0),math.min(231,y0+h-1) do
    local rank=owners[y] or 0
    if rank<8 then
     local id=objs[y*8+rank]
     if id then
      obj[id]=true
      all[id]=true
      local key=(id<<8)|(y-(y-y0)%8)
      if prev[i]~=key then count=count+1;prev[i]=key end
     end
     owners[y]=rank+1
    end
   end
  end
  -- On ordinary rows the high plane of column 0 controls group splits.
  -- Retain every low-plane and other-column fine-Y exception separately.
  -- This is a reference screen, not proof of timing near a PPU boundary.
  local groups,prior,active,hidden,ex=0,8,mask,0,0
  if reads==20244 then
   for y=8,231 do
    active=masks[y] or active
    if not raw[y] and active&8==0 then hidden=hidden+1 end
    if raw[y] or active&8==0 then prior=8
    else
     ex=ex+(exceptions[y] or 0)
     if changed[y] or fy[y]~=prior+1 then groups=groups+1 end
     prior=fy[y]
    end
   end
  end
  out:write(frames,' ',reads,' ',ctrl,' ',mask,' ',size(bg),' ',size(obj),' ',size(all),' ',count,' ',groups,' ',size(raw),' ',hidden,' ',ex,'\n')
  page,all,bg,obj,objs={},{},{},{},{}
  changed,fy,last,raw,masks={},{},{},{},{}
  exceptions={}
  reads=0
 end
 if frames>=@END@ then out:close();emu.stop(0)
 elseif frames+1>=@START@ and (frames+1-@START@)%@STRIDE@==0 then
  watch=emu.addMemoryCallback(read,emu.callbackType.read,0,0x1fff,ct,m)
  ntwatch=emu.addMemoryCallback(nt,emu.callbackType.read,0x2000,0x2fff,ct,m)
 end
end,emu.eventType.endFrame)
