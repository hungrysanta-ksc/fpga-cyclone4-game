-- SPDX-License-Identifier: MIT
-- Explicitly paced test producer with at most four live queue entries.
local src=assert(io.open(ROOT.."/arrivals.tsv","r"))
local due,bulk=nil,0
local function unhex(b)
 return (b:gsub('..',function(c)return string.char(tonumber(c,16))end))
end
rpc=function()
 local t=emu.getState().masterClock
 if not due then due=t+2000 end
 if t<due or sent-retired>=4 or sent>=TOTAL then return end
 local row=src:read("*l")
 if not row then TOTAL=sent;src:close();return end
 local p,b=row:match("^(%x+)\t(%x*)$")
 p=unhex(p);b=unhex(b)
 local g=string.unpack("<I2",p,9)
 sent=sent+1
 requests[sent]=p;tilePayload[sent]=b;frames[sent]=g-905
 frameRelease[g-905]=frameRelease[g-905] or t
 if p:byte(1)==3 then sealIndex[g-905]=sent end
 due=t+math.ceil((#p+1)*bytesToClock)
end
local function check_tiles(gen,bank)
 local s=file("tiles-"..gen..".bin")
 local n,pos=string.unpack("<I2",s)
 for i=1,n do
  local a,len
  a,len,pos=string.unpack("<I2I1",s,pos)
  local addr=a>=0x9000 and (bank==0 and 0x4000 or 0x8000)+a-0x9000 or (bank==0 and 0 or 0xc000)+a
  for j=0,len-1 do
   assert(emu.read(addr+j,emu.memType.snesVideoRam)==s:byte(pos+j),"tile "..gen.." at "..addr+j)
  end
  pos=pos+len
 end
 assert(pos==#s+1)
end
