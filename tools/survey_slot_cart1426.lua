-- SPDX-License-Identifier: MIT
-- Inject a checkpoint on the nearest fetched opcode in VBlank. Leave ROM untouched.
local m=emu.memType
local data=('@HEX@'):gsub('..',function(v) return string.char(tonumber(v,16)) end)
local function bits(i,sh,k) return (string.unpack('<i8',data,8*i+1)>>sh)&k end
local function put(a,v) emu.write(a,v,m.nesMemory) end
local function resume()
 for _,bank in ipairs({{m.nesInternalRam,11024,2048},{m.nesNametableRam,8976,2048},
                       {m.nesSpriteRam,520,256},{m.nesWorkRam,13072,8192},{m.nesSaveRam,13072,8192}}) do
  for i=0,math.min(emu.getMemorySize(bank[1]),bank[3])-1 do
   emu.write(i,data:byte(bank[2]+1+i),bank[1])
  end
 end
 for i=0,31 do emu.write(i,data:byte(65+8*(i%4)+i//4),m.nesPaletteRam) end
 local regs={2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),
             bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
 local mode=bits(33,10,3)*64
 for i,v in ipairs(regs) do put(0x8000,mode+i-1);put(0x8001,v) end
 put(0x8000,mode+bits(33,7,7))
 put(0xa000,1-bits(33,12,1))
 put(0xa001,128*bits(33,31,1)+64*bits(33,35,1))
 put(0xc000,bits(33,15,255))
 put(0xe000,0)
 if bits(33,13,1)==1 then put(0xe001,0) end
 put(0x4017,bits(20,19,3)*64)
 put(0x2000,128*bits(5,4,1)+8*bits(5,1,7)+4*bits(12,0,1))
 put(0x2001,bits(5,5,255))
 local s=emu.getState()
 s['ppu.videoRamAddr']=bits(12,1,32767)
 s['ppu.tmpVideoRamAddr']=bits(12,16,32767)
 s['ppu.writeToggle']=bits(12,34,1)==1
 s['apu.frameCounter.inhibitIRQ']=bits(20,19,1)==1
 s['apu.frameCounter.irqFlag']=bits(20,15,1)==1
 s['apu.frameCounter.newValue']=bits(20,19,3)*64
 s['apu.frameCounter.writeDelayCounter']=1
 s['mapper.irqCounter']=bits(33,23,255)
 s['mapper.irqReload']=bits(33,14,1)==1
 -- Both snapshots have already fetched the two-byte zero-page instruction.
 local pc=bits(1,0,65535)-2
 assert(emu.read(pc,m.nesMemory)==bits(1,16,255))
 s['cpu.pc']=pc;s['cpu.sp']=bits(1,24,255)
 s['cpu.ps']=bits(2,2,255);s['cpu.a']=bits(2,10,255);s['cpu.x']=bits(2,18,255);s['cpu.y']=bits(2,26,255)
 emu.setState(s)
end
local restored=false
local handler
local function step()
 local s=emu.getState()
 local elapsed=341*(s['ppu.scanline']-bits(7,14,511))+s['ppu.cycle']-bits(7,0,511)
 if elapsed<0 then return end
 assert(elapsed<=24)
 emu.removeMemoryCallback(handler,emu.callbackType.exec,0x8000,0xffff)
 resume()
 restored=true
 return bits(1,16,255)
end
local preroll=0
local function safe()
 local ok,n=pcall(step)
 if not ok then out:write('FAIL '..n);out:close();emu.stop(0);return end
 return n
end
emu.addEventCallback(function()
 preroll=preroll+1
 if preroll==30 then handler=emu.addMemoryCallback(safe,emu.callbackType.exec,0x8000,0xffff) end
 if preroll>=32 and not restored then out:write('FAIL no resume');out:close();emu.stop(0) end
end,emu.eventType.endFrame)
