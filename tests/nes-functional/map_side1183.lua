-- SPDX-License-Identifier: MIT
local base=...
local file=assert(io.open(base.."side.bin","rb"))
local log=assert(io.open(base.."sides.txt","w"))
local mt=emu.memType
local ready,start,runs,g,expected,first_visible
local palette,oam=mt.snesCgRam,mt.snesSpriteRam
local seed=file:read(1056)
for i=1,1056 do emu.write(i<=512 and i-1 or i-513,seed:byte(i),i<=512 and palette or oam) end
local function visible() first_visible=first_visible or emu.getState().masterClock end
for _,addr in ipairs({0x2104,0x2122}) do emu.addMemoryCallback(visible,emu.callbackType.write,addr,addr) end
local function load(a,s)
 for i=1,#s do emu.write(a+i-1,s:byte(i),mt.snesWorkRam) end
end
emu.addMemoryCallback(function() return emu.getState().masterClock-start>=ready and 1 or 0 end,emu.callbackType.read,0x606e,0x606e)
return {
 frame=function(gen)
  g=gen;first_visible=nil
  local n,k
  ready,n,k=string.unpack("<I4I2I2",file:read(8))
  load(0x2800,file:read(n));runs={}
  local src=0xa000
  for i=1,k do
   local kind,a,len=string.unpack("<I1I2I2",file:read(5))
   local bytes=file:read(len);load(src,bytes);src=src+len
   runs[i]={kind,a,bytes}
  end
  expected=file:read(1056)
 end,
 started=function(t) start=t end,
 check=function()
  assert(not first_visible or emu.getState().masterClock-first_visible<22*1364,"visible writes crossed a VBlank")
  for i=1,1056 do assert(emu.read(i<=512 and i-1 or i-513,i<=512 and palette or oam)==expected:byte(i),"palette/OAM byte "..i) end
  local sizes={0,0,0}
  for _,run in ipairs(runs) do
   local kind,a,bytes=table.unpack(run)
   local mem=({mt.snesVideoRam,mt.snesCgRam,mt.snesSpriteRam})[kind+1]
   for i=1,#bytes do
    assert(emu.read(a+i-1,mem)==bytes:byte(i),"side mismatch device "..kind.." offset "..(a+i-1))
   end
   sizes[kind+1]=sizes[kind+1]+#bytes
  end
  log:write(g," ",ready," ",table.concat(sizes," "),"\n");log:flush()
 end
}
