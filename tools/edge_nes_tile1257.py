# SPDX-License-Identifier: MIT
"""Call the fitted pre-DMA routine on a real Mesen beam with a single pending range."""
from masks_nes_tail1256 import test,Path,sys

EDGE=r"""
local w,v=emu.memType.snesWorkRam,emu.memType.snesVideoRam
local cases={
 {243,2048,'send'}, {244,2048,'wait'}, {243,2048,'stop'},
 {243,2048,'packet'}, {243,2048,'active'}, {243,2064,'oversize'},
 {252,384,'send'}, {253,384,'wait'}, {244,400,'wait'}
}
local function word(a,n)
 emu.write(a,n&255,w);emu.write(a+1,n>>8,w)
end
local i,armed,reads,latch,done=1,false,0,0,0
local out=assert(io.open(RESULT..".trace",'w'))
local function step()
 if i>#cases then return end
 local st=emu.getState()
 local line,n,mode=table.unpack(cases[i])
 if armed then
  out:write(i,' ',latch,' ',done,' ',reads,' ',st['ppu.scanline'],' ',st['memoryManager.hClock'],'\n')
  out:flush()
  if mode~='active' and mode~='oversize' then assert(latch==line,'latch '..i) end
  assert(done==(mode=='send' and 1 or 0),'transfer '..i)
  assert(emu.read(0x1236,w)==(mode=='stop' and 1 or 0),'stop flag')
  assert(emu.read(0x1250,w)==(done==1 and 0 or 8),'retirement')
  if mode=='packet' then assert(reads==1) end
  if mode=='stop' then assert(reads==2) end
  for k=0,n-1 do
   assert(emu.read(0xc000+k,v)==(done==1 and ((13*k+57)&255) or 0x55),'VRAM')
  end
  assert(st['ppu.scanline']>=line and st['ppu.scanline']<261,'late DMA')
  armed=false;i=i+1
  if i>#cases then
   out:close()
   local f=assert(io.open(RESULT,'w'));f:write(#cases);f:close();emu.stop(0);return
  end
  word(0x1024,0)
  return
 end
 word(0x1024,0)
 if st['ppu.scanline']~=line or st['memoryManager.hClock']>350 then return end
 armed=true;reads=0;latch=0;done=0
 word(0x1024,1);word(0x1034,1);word(0x1032,mode=='active' and 1 or 0)
 word(0x1252,0);word(0x1250,8);word(0x1236,0)
 word(0x4000,0x8000);word(0x4002,0xc000);word(0x4004,n)
 for k=0,n-1 do emu.write(0x18000+k,(13*k+57)&255,w);emu.write(0xc000+k,0x55,v) end
end
emu.addMemoryCallback(function()
 local ok,err=pcall(step)
 if not ok then out:write(tostring(err));out:flush();emu.stop(1) end
end,emu.callbackType.exec,0x7e1c00,0x7e1c00)
emu.addMemoryCallback(function() latch=emu.getState()['ppu.scanline'] end,emu.callbackType.read,0x2137,0x2137)
emu.addMemoryCallback(function() done=done+1 end,emu.callbackType.write,0x420b,0x420b)
emu.addMemoryCallback(function()
 if cases[i][3]=='stop' then reads=reads+1;return reads==2 and 128 or 0 end
 return 0
end,emu.callbackType.read,0x6001,0x6001)
emu.addMemoryCallback(function()
 if cases[i][3]=='packet' then reads=reads+1;return 1 end
 return 0
end,emu.callbackType.read,0x6000,0x6000)
"""
if __name__=="__main__":
    root,mesen=map(Path,sys.argv[1:])
    test(root,mesen,custom=(bytes.fromhex("c23020f82d80f9ea"),EDGE,"bound.log",9))
