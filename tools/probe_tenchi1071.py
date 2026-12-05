"""Record unmodified SXROM opening mask, backdrop and visible colors without input."""
import json, os, subprocess, tempfile, zlib
from pathlib import Path
from prepare_compat1071 import OUT, TENCHI
from probe_mmc1_1063 import MESEN


def main():
    rom = Path.home() / "Downloads/test" / TENCHI[0]
    assert zlib.crc32(rom.read_bytes()) == TENCHI[1]
    with tempfile.TemporaryDirectory(prefix="tenchi1071-") as scratch:
        d=Path(scratch)
        lua=d/"logo.lua"
        lua.write_text("local dir="+json.dumps(d.as_posix()+"/")+"\n"+"""local f=assert(io.open(dir.."logo.txt","w"))
local frame,mask=0,0
emu.addMemoryCallback(function(a,v)
 local st=emu.getState()
 f:write(string.format("MASK %d %d %d %02x\\n",frame,st['ppu.scanline'],st['ppu.cycle'],v))
 mask=v
end,emu.callbackType.write,0x2001,0x2001)
emu.addMemoryCallback(function(a,v)
 if a==0x2006 or frame==30 or frame==60 or frame==180 then
  local st=emu.getState()
  f:write(string.format("REG %d %d %d %04x %02x\\n",frame,st['ppu.scanline'],st['ppu.cycle'],a,v))
 end
end,emu.callbackType.write,0x2000,0x2007)
emu.addEventCallback(function()
 if frame<60 or frame%10==0 then
 local buf=emu.getScreenBuffer(); local counts={};local n=0;local dominant=0
 for _,p in ipairs(buf) do
  if not counts[p] then counts[p]=0;n=n+1 end
  counts[p]=counts[p]+1;if counts[p]>dominant then dominant=counts[p] end
 end
 f:write(string.format("FRAME %d %02x %d %d\\n",frame,mask,n,#buf-dominant))
 if frame==20 then
 local o=assert(io.open(dir.."title.chr","wb"));local b={}
 for i=0,8191 do b[#b+1]=string.char(emu.read(i,emu.memType.nesChrRam)) end
 o:write(table.concat(b));o:close() end
 if frame%30==0 or (frame>=13 and frame<=30) then
 local o=assert(io.open(dir.."logo"..frame..".rgb","wb"));local b={}
 for _,p in ipairs(buf) do b[#b+1]=string.char((p>>16)&255,(p>>8)&255,p&255) end
 o:write(table.concat(b));o:close() end
 end
 frame=frame+1
 if frame==601 then f:close();emu.stop(0) end
end,emu.eventType.endFrame)
""",encoding="utf-8")
        with (OUT/"tenchi-reference.log").open("wb") as log:
            subprocess.run([MESEN,"--testRunner",lua,rom,"--timeout=120","--doNotSaveSettings",
               "--debug.scriptWindow.allowIoOsAccess=true","--preferences.overrideSaveDataFolder=true",
               "--preferences.saveDataFolder="+scratch],env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),
               cwd=d,stdout=log,stderr=subprocess.STDOUT,timeout=150,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        (OUT/"tenchi-mask.trace").write_bytes((d/"logo.txt").read_bytes())
        (OUT/"tenchi-title.chr").write_bytes((d/"title.chr").read_bytes())
        from PIL import Image
        sheet=Image.new("RGB",(7*128,3*120))
        for i in range(21):
            rgb=(d/f"logo{i*30}.rgb").read_bytes()
            sheet.paste(Image.frombytes("RGB",(256,240),rgb).resize((128,120)),(i%7*128,i//7*120))
        sheet.save(OUT/"tenchi-reference.png")
        # Keep the game pixels private and compare independent palette encodings by position.
        for i in range(13,31):
            (OUT/f"tenchi-reference-{i}.rgb").write_bytes((d/f"logo{i}.rgb").read_bytes())

if __name__=="__main__":main()
