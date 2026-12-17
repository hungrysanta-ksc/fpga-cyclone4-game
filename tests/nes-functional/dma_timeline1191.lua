-- SPDX-License-Identifier: MIT
-- Observe the A-bus byte reads/writes following each actual MDMAEN strobe.
local base,generation,bind,trace_oam=...
local origin=tonumber(DMA_CLOCK_ORIGIN) or 0
local out=assert(io.open(base.."dma-events","w"))
local regs={}
local active,permit
local bport=trace_oam and assert(io.open(base.."oam-port","w"))
local first_write,last_write,first_line,last_line,count
if bport then
 bind(emu.callbackType.write,0x2104,0x2104,function()
  local s=emu.getState()
  first_write=first_write or s.masterClock-origin;first_line=first_line or s["ppu.scanline"]
  last_write=s.masterClock-origin;last_line=s["ppu.scanline"];count=(count or 0)+1
 end)
end
local function event(tag,...)
 local s=emu.getState()
 local fields={generation() or -1,tag,s.masterClock-origin,s["ppu.scanline"],...}
 out:write(table.concat(fields," "),"\n")
end
bind(emu.callbackType.write,0x4300,0x437f,function(a,v)
 regs[a]=v
end)
bind(emu.callbackType.write,0x420b,0x420b,function(_,mask)
 assert(not active,"overlapping general DMA transfers")
 local ch=0
 while mask>1 do assert(mask%2==0);ch=ch+1;mask=mask//2 end
 local b=0x4300+16*ch
 local n=(regs[b+5] or 0)+256*(regs[b+6] or 0)
 assert(n>0 and (regs[b]&0x18)==0,"expected incrementing A-bus transfer")
 local addr=regs[b+2]+256*regs[b+3]+65536*regs[b+4]
 active={channel=ch,left=n,addr=addr,reverse=(regs[b]&128)~=0}
 local ending=(addr+n)&65535
 regs[b+2]=ending&255;regs[b+3]=ending>>8
 event("begin",ch,regs[b],regs[b+1],n)
end)
local function data(a,reverse)
 -- $2180 also accesses WRAM. Count only the programmed A-bus address and
 -- direction, otherwise the indirect WRAM access can count the same byte twice.
 if not active or active.reverse~=reverse or active.addr~=a then return end
 active.left=active.left-1;active.addr=(a&0xff0000)|((a+1)&65535)
 if active.left==0 then event("end",active.channel);active=nil end
end
for _,pair in ipairs({{0x400000,0x4000ff},{0x7e1800,0x7e19ff},{0x7ea000,0x7effff},{0x7f0000,0x7f1fff}}) do
 bind(emu.callbackType.read,pair[1],pair[2],function(a)data(a,false)end)
end
for _,pair in ipairs({{0x406000,0x4075ff},{0x412000,0x413fff}}) do
 bind(emu.callbackType.write,pair[1],pair[2],function(a)data(a,true)end)
end
bind(emu.callbackType.write,0x5b,0x5b,function(_,v)
 if v==0 then permit=nil;return end
 assert(v==1 and emu.getState()["ppu.scanline"]>=225,"invalid blank admission")
 permit=emu.getState().masterClock;event("permit")
end)
bind(emu.callbackType.write,0x606b,0x606b,function()permit=nil end)
bind(emu.callbackType.write,0x2107,0x2107,function()
 local s=emu.getState()
 assert(not active and (not permit or (s.masterClock-permit<22*1364 and s["ppu.scanline"]<=246)))
 if bport then
  bport:write(table.concat({generation(),count or 0,first_write or 0,first_line or 0,last_write or 0,last_line or 0}," "),"\n")
  bport:flush();count=nil;first_write=nil;first_line=nil;last_write=nil;last_line=nil
 end
 event("show");out:flush();permit=nil
end)
