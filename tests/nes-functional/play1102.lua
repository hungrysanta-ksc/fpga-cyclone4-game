-- Prime a native checkpoint test from live game RAM and mapper writes at NMI.
local out=assert(io.open(@OUT@,"wb"))
local frame,ctrl,mask,sel,mir,ram,latch,irq,bank=0,0,0,0,0,0,0,0,0
local regs={0,2,4,5,6,7,0,1}
local shots={}
local serial,bitcount=0,0
if @SU@ then regs={12,0,0,0,0,0,0,0} end
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if (a&7)==0 then ctrl=v elseif (a&7)==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a,v)
 bank=v
 if @SU@ then
  if v>=128 then serial,bitcount=0,0;regs[1]=regs[1]|12
  else
   serial=serial|((v&1)<<bitcount);bitcount=bitcount+1
   if bitcount==5 then regs[1+((a>>13)&3)]=serial;serial,bitcount=0,0 end
  end
  return
 end
 a=a&0xe001
 if a==0x8000 then sel=v;if @HKROM@ and (sel&32)==0 then ram=0 end
 elseif a==0x8001 then regs[1+(sel&7)]=v
 elseif a==0xa000 then mir=v elseif a==0xa001 and (not @HKROM@ or (sel&32)~=0) then ram=v
 elseif a==0xc000 then latch=v elseif a>=0xe000 then irq=a&1 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 local dq=@SU@
 if @HKROM@ then
  local function press(i) return frame>=i and frame<i+5 end
  emu.setInput({start=(frame>=90 and frame<470 or frame>760) and frame%101<6,
    a=frame>125 and (frame<470 or frame>690) and frame%43<6,
    select=press(510) or press(550) or press(590),
    right=frame>1500 and frame%150<85},0)
  return
 end
 emu.setInput({start=frame>=90 and (frame<740 or @ADVANCE@ and frame<@ADVANCE@ or dq and frame>1350) and frame%101<6,
  a=frame>125 and (not dq or frame<1300 or frame>1880) and frame%43<6,
  b=@PICK@ and frame>4600 and frame%79<6,
  right=not dq and (not @PICK@ or frame>7400) and frame>760 and frame%150<85 or dq and frame>=1610 and frame<1860 and frame%30<5,
  up=@WORLD1@ and frame>=920 and frame<1000,
  down=dq and frame>=1360 and frame<1600 and frame%55<5},0)
end,emu.eventType.inputPolled)
local function dump(kind,n)
 local row={}
 for i=0,n-1 do row[#row+1]=string.char(emu.read(i,kind)) end
 out:write(table.concat(row))
end
local function snap(a)
 if frame<@FRAME@ or ((mask&24)==0 and not @BLANK_NMI@) then return end
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 out:write(table.concat({frame,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  ctrl,mask,sel,mir,ram,latch,irq,bank,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],
  s['ppu.scanline'],s['ppu.cycle'],table.unpack(regs)},' '),'\n')
 dump(m.nesInternalRam,2048);dump(m.nesNametableRam,2048);dump(m.nesSpriteRam,256)
 dump(m.nesPaletteRam,32)
 for _,k in ipairs({m.nesSaveRam,m.nesWorkRam,m.nesChrRam}) do
  local n=emu.getMemorySize(k)
  out:write(string.pack('<I4',n));dump(k,n)
 end
 local png=emu.takeScreenshot()
 out:write(png,table.concat(shots));out:close();emu.stop(0)
end
emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end
 if frame==@FRAME@ then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(snap,emu.callbackType.exec,a,a)
 end
 if frame>@FRAME@+400 then out:close();emu.stop(1) end
end,emu.eventType.endFrame)
