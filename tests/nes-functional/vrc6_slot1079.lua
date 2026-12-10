local src=assert(io.open(@SLOT@,"rb")):read("*a")
local log=assert(io.open(@TRACE@,"w"))
local m=emu.memType
local function wd(i) return string.unpack("<i8",src,i*8+1) end
local function bits(i,sh,mask) return (wd(i)>>sh)&mask end
local function init()
 for _,v in ipairs({{m.nesInternalRam,11024,2048},{m.nesNametableRam,8976,2048},{m.nesSpriteRam,520,256}}) do
  for a=0,v[3]-1 do emu.write(a,src:byte(1+v[2]+a),v[1]) end
 end
 for i=0,31 do emu.write(i,src:byte(65+(i%4)*8+(i//4)),m.nesPaletteRam) end
 emu.write(0x8000,bits(33,0,15),m.nesMemory)
 emu.write(0xc000,bits(33,4,31),m.nesMemory)
 emu.write(0xb003,bits(33,9,255),m.nesMemory)
 for i=0,7 do emu.write(0xd000+(i//4)*0x1000+(i%4),bits(34,i*8,127),m.nesMemory) end
 for i=0,8191 do emu.write(i,src:byte(13073+i),m.nesWorkRam) end
 emu.write(0x2000,0x80+bits(5,2,1)*16+bits(5,1,1)*8+bits(5,3,1)*32,m.nesMemory)
 emu.write(0x2001,0x1e,m.nesMemory)
 -- A fresh reference APU otherwise asserts an extra frame IRQ in the battle menu.
 emu.write(0x4017,bits(20,19,3)*64,m.nesMemory)
 emu.write(0xf000,bits(33,17,255),m.nesMemory)
 emu.write(0xf001,bits(33,43,1)+bits(33,42,1)*2+bits(33,44,1)*4,m.nesMemory)
 local s=emu.getState()
 s["apu.frameCounter.inhibitIRQ"]=bits(20,19,1)==1
 s["apu.frameCounter.irqFlag"]=bits(20,15,1)==1
 s["apu.frameCounter.newValue"]=bits(20,19,3)*64
 s["apu.frameCounter.writeDelayCounter"]=1
 s["ppu.videoRamAddr"]=bits(12,1,32767)
 s["ppu.tmpVideoRamAddr"]=bits(12,16,32767)
 s["ppu.writeToggle"]=bits(12,34,1)==1
  -- Both physical snapshots lie at the end of a two-byte zero-page instruction.
 local pc=bits(1,0,65535)-2
 assert(emu.read(pc,m.nesMemory)==bits(1,16,255))
 s['cpu.pc']=pc;s['cpu.sp']=bits(1,24,255);s['cpu.ps']=bits(2,2,255);s['cpu.a']=bits(2,10,255);s['cpu.x']=bits(2,18,255);s['cpu.y']=bits(2,26,255)
 emu.setState(s)
end
local field=-1;local pending=false;local writes=0
emu.addMemoryCallback(function()
 if pending then pending=false; init();field=0;return bits(1,16,255) end
end,emu.callbackType.exec,0x8000,0xffff)
emu.addMemoryCallback(function(a,v) writes=writes+1 end,emu.callbackType.write,0x2007,0x2007)
emu.addEventCallback(function() emu.setInput({up=@UP@ and field>=2},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if field<0 then pending=true;return end

 local p=emu.getScreenBuffer();local hash=0;local freq={}
 for i=1,#p do hash=((hash*31)~p[i])&0xffffffff;freq[p[i]]=1 end
 local count=0;for _ in pairs(freq) do count=count+1 end
 local nt=0;for i=0,2047 do nt=((nt*31)~emu.read(i,m.nesNametableRam))&0xffffffff end
 log:write(string.format("%d %08x %d %08x %d\n",field,hash,count,nt,writes))
 field=field+1;writes=0
 if field==180 then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
