-- Recreate the saved chapter scene in the reference PPU. Emit complete
-- pictures so that a palette match cannot conceal misplaced portrait tiles.
local file=assert(io.open(ROOT.."/slot.bin","rb"))
local bytes=file:read("*a")
file:close()
local m=emu.memType
local function bits(i,shift,mask) return (string.unpack("<i8",bytes,8*i+1)>>shift)&mask end
local function cpu(addr,value) emu.write(addr,value,m.nesMemory) end
local field=-1
local pending=false
local function restore()
 for _,r in ipairs({{m.nesSpriteRam,65,256},{m.nesChrRam,98,4096},{m.nesNametableRam,610,2048},
                    {m.nesInternalRam,866,2048},{m.nesSaveRam,1122,8192}}) do
  for a=0,r[3]-1 do emu.write(a,bytes:byte(1+8*r[2]+a),r[1]) end
 end
 for i=0,31 do emu.write(i,bytes:byte(65+(i%4)*8+i//4),m.nesPaletteRam) end
 local mode=bits(33,10,3)<<6
 local banks={bits(33,39,255),bits(33,47,255),bits(33,55,255),
              bits(34,0,255),bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)}
 for i=0,7 do cpu(0x8000,mode+i);cpu(0x8001,banks[i+1]) end
 cpu(0x8000,mode+bits(33,7,7));cpu(0xa000,1-bits(33,12,1));cpu(0xa001,0x80)
 cpu(0xe000,0);cpu(0xc000,bits(33,15,255));if bits(33,13,1)==1 then cpu(0xe001,0) end
 for half=0,1 do
  local a=half*4096+(bits(35,50+half,1)==1 and 0xfe8 or 0xfd0)
  emu.read(0x2002,m.nesMemory);cpu(0x2006,a>>8);cpu(0x2006,a&255);emu.read(0x2007,m.nesMemory)
 end
 cpu(0x4017,bits(20,19,3)*64)
 cpu(0x2000,(bits(5,4,1)<<7)+(bits(5,2,1)<<4)+(bits(5,1,1)<<3)+(bits(5,3,1)<<5))
 cpu(0x2001,bits(5,5,255))
 local s=emu.getState()
 s['ppu.videoRamAddr']=bits(12,1,32767);s['ppu.tmpVideoRamAddr']=bits(12,16,32767)
 s['ppu.writeToggle']=bits(12,34,1)==1
 local pc=bits(1,0,65535)-1
 assert(emu.read(pc,m.nesMemory)==bits(1,16,255))
 s['cpu.pc']=pc;s['cpu.sp']=bits(1,24,255);s['cpu.ps']=bits(2,2,255)
 s['cpu.a']=bits(2,10,255);s['cpu.x']=bits(2,18,255);s['cpu.y']=bits(2,26,255)
 emu.setState(s)
end
emu.addMemoryCallback(function()
 if pending then pending=false;restore();field=0;return bits(1,16,255) end
end,emu.callbackType.exec,0x8000,0xffff)
emu.addEventCallback(function()
 if field<0 then pending=true;return end
 field=field+1
 if field<=8 then
  local f=assert(io.open(ROOT.."/dialogue-"..field..".ppm","wb"))
  f:write("P6\n256 240\n255\n")
  local p=emu.getScreenBuffer()
  for y=0,239 do
   local row={}
   for x=0,255 do local v=p[256*y+x+1];row[#row+1]=string.char(v>>16&255,v>>8&255,v&255) end
   f:write(table.concat(row))
  end
  f:close()
 end
 if field==8 then emu.stop(0) end
end,emu.eventType.endFrame)
