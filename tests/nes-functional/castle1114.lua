local src=(@SLOT@):gsub("..",function(pair)return string.char(tonumber(pair,16))end)
local log=assert(io.open(@OUT@,"wb"))
local m=emu.memType
local function wd(i) return string.unpack("<i8",src,i*8+1) end
local function bits(i,sh,mask) return (wd(i)>>sh)&mask end
local history={}
local ctrl,mask=0,0
local function reg(a,v)
 history[#history+1]=string.pack("<I2I2B",0,a,v)
end
local function init()
 for _,v in ipairs({{m.nesInternalRam,12040,2048},{m.nesNametableRam,9992,2048},{m.nesSpriteRam,520,256},{m.nesMapperRam,776,1024}}) do
  for a=0,v[3]-1 do emu.write(a,src:byte(1+v[2]+a),v[1]) end
 end
 for i=0,31 do emu.write(i,src:byte(65+(i%4)*8+(i//4)),m.nesPaletteRam) end
 local function put(a,v)
  emu.write(a,v,m.nesMemory)
  reg(a,v)
 end
 put(0x5100,bits(33,0,3))
 put(0x5101,bits(35,50,3))
 put(0x5102,bits(33,2,3))
 put(0x5103,bits(33,4,3))
 put(0x5104,bits(33,6,3))
 put(0x5105,bits(33,8,255))
 put(0x5106,bits(33,48,255))
 put(0x5107,bits(33,56,3))
 for i=0,3 do put(0x5114+i,bits(33,16+i*8,255)) end
 for i=0,11 do put(0x5120+i,src:byte(273+i)) end
 put(0x5203,bits(35,56,255))
 put(0x5204,bits(36,1,1)*128)
 emu.write(0x2000,0x80+bits(5,2,1)*16+bits(5,1,1)*8+bits(5,3,1)*32,m.nesMemory)
 emu.write(0x2001,0x1e,m.nesMemory)
 -- A fresh reference APU otherwise asserts an extra frame IRQ in the battle menu.
 emu.write(0x4017,bits(20,19,3)*64,m.nesMemory)
 local s=emu.getState()
 s["apu.frameCounter.inhibitIRQ"]=bits(20,19,1)==1
 s["apu.frameCounter.irqFlag"]=bits(20,15,1)==1
 s["apu.frameCounter.newValue"]=bits(20,19,3)*64
 s["apu.frameCounter.writeDelayCounter"]=1
 s["ppu.videoRamAddr"]=bits(12,1,32767)
 s["ppu.tmpVideoRamAddr"]=bits(12,16,32767)
 s["ppu.writeToggle"]=bits(12,34,1)==1
 local pc=bits(1,0,65535)-(bits(1,16,255)==0x48 and 1 or 2)
 assert(emu.read(pc,m.nesMemory)==bits(1,16,255))
 s['cpu.pc']=pc;s['cpu.sp']=bits(1,24,255);s['cpu.ps']=bits(2,2,255);s['cpu.a']=bits(2,10,255);s['cpu.x']=bits(2,18,255);s['cpu.y']=bits(2,26,255)
 emu.setState(s)
end
local pending=false
local field=-1
local snaps={}
local function dump(kind,n)
 local row={}
 for i=0,n-1 do row[#row+1]=string.char(emu.read(i,kind)) end
 return table.concat(row)
end
emu.addMemoryCallback(function(a,v)
 if field>=0 then reg(a,v) end
end,emu.callbackType.write,0x5000,0x5fff)
emu.addMemoryCallback(function(a,v)
 if (a&7)==0 then ctrl=v elseif (a&7)==1 then mask=v end
end,emu.callbackType.write,0x2000,0x3fff)
emu.addMemoryCallback(function(a)
 if pending then pending=false;local ok,err=pcall(init);if not ok then log:write(err);log:close();emu.stop(1);return end;field=0;return bits(1,16,255) end
 if field<0 or a~=0xe053 then return end
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 local meta=table.concat({field,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  ctrl,mask,0,0,0,0,0,0,s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],
  s['ppu.scanline'],s['ppu.cycle'],0,2,4,5,6,7,0,1},' ')..'\n'
 local body=dump(m.nesInternalRam,2048)..dump(m.nesNametableRam,2048)..dump(m.nesSpriteRam,256)..dump(m.nesPaletteRam,32)..string.rep('\0',12)
 snaps[field]=meta..body..dump(m.nesMapperRam,1024)..'HISTORY'..table.concat(history)
end,emu.callbackType.exec,0x8000,0xffff)
emu.addEventCallback(function() emu.setInput({up=@UP@ and field>=1},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if field<0 then pending=true;return end
 local p=emu.getScreenBuffer();local hash=0;local freq={}
 for i=1,#p do hash=((hash*31)~p[i])&0xffffffff;freq[p[i]]=1 end
 local count=0;for _ in pairs(freq) do count=count+1 end
 local snap=snaps[field] or ''
 local png=emu.takeScreenshot()
 log:write(string.pack('<I4I4I4I4I4',field,count,hash,#snap,#png),snap,png)
 field=field+1
 if field==160 then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
