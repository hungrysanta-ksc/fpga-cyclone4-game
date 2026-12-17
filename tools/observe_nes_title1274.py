# SPDX-License-Identifier: MIT
"""Measure title changes; PPU nametables are not SNES map journal entries."""
import sys,subprocess,zlib,tempfile
from pathlib import Path

LUA=r"""
local fd=assert(io.open("OUTFILE","wb"))
local m=emu.memType
local function bytes(mem,size)
 local q={}
 for i=0,size-1 do q[#q+1]=string.char(emu.read(i,mem)) end
 return table.concat(q)
end
local frames=0
local fetches=assert(io.open("FETCHES","wb"))
local t={}
local watch
local function fetch(a,v)
 if a&8==0 then
  local x=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
  t[#t+1]=string.pack("<I2I2",a,x.address>>4)
 end
end
local stats=assert(io.open('OUTCOLS','w'))
local pad={up=false,down=false,left=false,right=false,a=false,b=false,start=false,select=false}
emu.addEventCallback(function()
 frames=frames+1
 if watch then
  emu.removeMemoryCallback(watch,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
  fetches:write(string.pack("<I2I2",frames,#t),table.concat(t))
  t={};watch=nil
 end
 if frames>=10 and frames<440 then
  watch=emu.addMemoryCallback(fetch,emu.callbackType.read,0,0x1fff,emu.cpuType.nes,m.nesPpuMemory)
 end
 emu.setInput(pad,0);emu.setInput(pad,1)
 local r={bytes(m.nesPaletteRam,32),bytes(m.nesNametableRam,2048),bytes(m.nesSpriteRam,256)}
 for i=0,7 do
  local p=emu.convertAddress(i*1024,m.nesPpuMemory,emu.cpuType.nes)
  r[#r+1]=string.pack("<I4",p.address)
 end
 local screen=emu.getScreenBuffer()
 local c={}
 local n=0
 for i=1,#screen,7 do
  local p=screen[i]
  if not c[p] then c[p]=true;n=n+1 end
 end
 if frames%10==0 or frames==12 or frames==172 or frames==197 then
  local columns,whites,maxlen=0,0,0
  for x=0,255 do
   local longest,length=0,0
   for y=8,231 do
    local k=screen[1+x+y*256]
    if ((k>>16)&255)>210 and ((k>>8)&255)>210 and (k&255)>210 then
      length=length+1;whites=whites+1
      if length>longest then longest=length end
    else length=0 end
   end
   if longest>=64 then columns=columns+1 end
   if longest>maxlen then maxlen=longest end
  end
  stats:write(frames,",",columns,",",whites,",",maxlen,"\n")
 end
 r[#r+1]=string.pack("<I4",n)
 fd:write(table.concat(r))
 if frames==480 then fetches:close();stats:close();fd:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""

def run(root,mesen,rom):
    assert zlib.crc32(rom.read_bytes())==0x5a04eed7
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"observe.lua").write_text(LUA.replace("FETCHES",(wd/"fetches.bin").as_posix()).replace("OUTFILE", (wd/"ppu.bin").as_posix()).replace("OUTCOLS",(wd/"columns.csv").as_posix()))
        with (root/"title.log").open("wb") as log:
            subprocess.run([mesen.resolve(),"--testRunner",wd/"observe.lua",rom.resolve(),"--timeout=80","--doNotSaveSettings",
                            "--preferences.overrideSaveDataFolder=true",f"--preferences.saveDataFolder={wd}",
                            "--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                           timeout=95,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        b=(wd/"ppu.bin").read_bytes()
        assert len(b)==2372*480,len(b)
        (root/"title.bin").write_bytes(b)
        (root/"fetches.bin").write_bytes((wd/"fetches.bin").read_bytes())
        (root/"columns.csv").write_bytes((wd/"columns.csv").read_bytes())
if __name__=="__main__":run(*map(Path,sys.argv[1:]))
