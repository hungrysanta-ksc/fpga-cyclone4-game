local out=assert(io.open(@OUT@,"wb"))
local frame,ctrl,mask,cmd,audio=0,0,0,0,0
local regs,shots,low={}, {}, {}
for i=1,16 do regs[i]=0 end
local m=emu.memType
emu.addMemoryCallback(function(a,v)
 if a==0x2000 then ctrl=v else mask=v end
end,emu.callbackType.write,0x2000,0x2001)
emu.addMemoryCallback(function(a,v)
 if a<0xa000 then cmd=v&15
 elseif a<0xc000 then regs[cmd+1]=v;if cmd==8 then low[v]=true end
 else audio=audio+1 end
end,emu.callbackType.write,0x8000,0xffff)
emu.addEventCallback(function()
 emu.setInput({start=frame>50 and (frame<700 or (frame>1100 and frame<1580)) and frame%97<5,
  down=frame>495 and frame<850 and frame%97<5,a=frame>130 and frame%35<6},0)
end,emu.eventType.inputPolled)
local function dump(kind,n)
 local row={}
 for i=0,n-1 do row[#row+1]=string.char(emu.read(i,kind)) end
 out:write(table.concat(row))
end
local function snap(a)
 if frame<@FRAME@ or (mask&24)==0 then return end
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 out:write(table.concat({frame,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  ctrl,mask,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],s['ppu.scanline'],s['ppu.cycle'],audio,cmd,table.unpack(regs)},' '),'\n')
 for i=0,255 do if low[i] then out:write(i,' ') end end
 out:write('\n')
 dump(m.nesInternalRam,2048);dump(m.nesNametableRam,2048);dump(m.nesSpriteRam,256)
 dump(m.nesPaletteRam,32)
 local n=emu.getMemorySize(m.nesWorkRam)
 if n>=8192 then dump(m.nesWorkRam,8192) end
 out:write(emu.takeScreenshot(),table.concat(shots));out:close();emu.stop(0)
end
emu.addEventCallback(function()
 frame=frame+1
 if frame%150==0 then shots[#shots+1]=emu.takeScreenshot() end
 if frame==@FRAME@ then
  local a=emu.read(0xfffa,m.nesMemory)+256*emu.read(0xfffb,m.nesMemory)
  emu.addMemoryCallback(snap,emu.callbackType.exec,a,a)
 end
 if frame>@FRAME@+400 then out:write('NO_MATCH\n',table.concat(shots));out:close();emu.stop(0) end
end,emu.eventType.endFrame)
