local function wd(i) return string.unpack("<i8",src,i*8+1) end
local function bits(i,sh,mask) return (wd(i)>>sh)&mask end
local function init()
 for _,v in ipairs({{m.nesInternalRam,11024,2048},{m.nesSaveRam,13072,1024},{m.nesNametableRam,8976,2048},{m.nesSpriteRam,520,256}}) do
  for a=0,v[3]-1 do emu.write(a,src:byte(1+v[2]+a),v[1]) end
 end
 for i=0,31 do emu.write(i,src:byte(65+(i%4)*8+(i//4)),m.nesPaletteRam) end
 local banks={2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
 local mode=bits(33,10,3)*64+bits(33,3,1)*32
 for i,a in ipairs(banks) do emu.write(0x8000,mode+i-1,m.nesMemory);emu.write(0x8001,a,m.nesMemory) end
 emu.write(0x8000,mode+bits(33,7,7),m.nesMemory)
 emu.write(0xa000,1-bits(33,12,1),m.nesMemory);emu.write(0xa001,bits(33,1,3)*16+bits(33,31,1)*128+bits(33,35,1)*64,m.nesMemory)
 emu.write(0x2000,0x80+bits(5,2,1)*16+bits(5,1,1)*8+bits(5,3,1)*32,m.nesMemory)
 emu.write(0x2001,0,m.nesMemory)
 -- A fresh reference APU otherwise asserts an extra frame IRQ after restoring the slot.
 emu.write(0x4017,bits(20,19,3)*64,m.nesMemory)
 emu.write(0xc000,bits(33,15,255),m.nesMemory)
 emu.write(bits(33,13,1)==1 and 0xe001 or 0xe000,0,m.nesMemory)
 local s=emu.getState()
 s["apu.frameCounter.inhibitIRQ"]=bits(20,19,1)==1
 s["apu.frameCounter.irqFlag"]=bits(20,15,1)==1
 s["apu.frameCounter.newValue"]=bits(20,19,3)*64
 s["apu.frameCounter.writeDelayCounter"]=1
 s["mapper.irqCounter"]=bits(33,23,255)
 s["mapper.irqReload"]=bits(33,14,1)==1
 s["ppu.videoRamAddr"]=bits(12,1,32767)
 s["ppu.tmpVideoRamAddr"]=bits(12,16,32767)
 s["ppu.writeToggle"]=bits(12,34,1)==1
 local pc=bits(1,0,65535)-1
 assert(emu.read(pc,m.nesMemory)==bits(1,16,255))
 s['cpu.pc']=pc;s['cpu.sp']=bits(1,24,255)
 s['cpu.ps']=bits(2,2,255);s['cpu.a']=bits(2,10,255);s['cpu.x']=bits(2,18,255);s['cpu.y']=bits(2,26,255)
 emu.setState(s)
end


local initialized=false
emu.addMemoryCallback(function()
 if not initialized and frame>=2300 then
   initialized=true;init()
   sel=bits(33,10,3)*64+bits(33,3,1)*32+bits(33,7,7)
   ram=bits(33,1,3)*16+bits(33,31,1)*128+bits(33,35,1)*64
   mir=1-bits(33,12,1)
   regs={2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
 end
end,emu.callbackType.exec,0xffad,0xffad)
