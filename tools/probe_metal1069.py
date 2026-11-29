"""Record visible reference frames and mapper bank writes near sprite fetches."""
import json, os, subprocess, tempfile
from pathlib import Path
from zlib import crc32
from probe_mixed1067 import CASES,MESEN
from prepare_compat1069 import OUT

def main():
    rom=Path.home()/"Downloads/test"/CASES[192][0]
    assert crc32(rom.read_bytes())==CASES[192][1]
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        lua=tmp/"capture.lua"
        lua.write_text('''local f=assert(io.open(@OUT@,"w"))
local frame=0
emu.addMemoryCallback(function(a,v)
 local s=emu.getState()
 local y,x=s["ppu.scanline"],s["ppu.cycle"]
 if y==143 or (y>=0 and y<240 and x>=268 and x<=279) then
  f:write(string.format("MAP %d %d %d %04x %02x\\n",frame,y,x,a,v))
 end
end,emu.callbackType.write,0x8000,0x9fff)
emu.addEventCallback(function()
 emu.setInput({start=frame>240 and frame%121<5,a=frame>280 and frame%37<5},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if frame<220 and frame%4==0 then
  local counts={} local p=emu.getScreenBuffer()
  for _,v in ipairs(p) do counts[v]=(counts[v] or 0)+1 end
  local total,ma=0,0 for _,v in pairs(counts) do total=total+1 ma=math.max(ma,v) end
  f:write(string.format("FRAME %d colors=%d minority=%d\\n",frame,total,#p-ma))
 end
 frame=frame+1
 if frame==1800 then f:write("END\\n") f:close() emu.stop(0) end
end,emu.eventType.endFrame)'''.replace("@OUT@",json.dumps((tmp/"trace").as_posix())),encoding="utf8")
        with (OUT/"ref.log").open("wb") as f:
            subprocess.run([MESEN,"--testRunner",lua,rom,"--timeout=180","--doNotSaveSettings","--nes.autoConfigureInput=false","--nes.port1.type=NesController","--debug.scriptWindow.allowIoOsAccess=true","--preferences.overrideSaveDataFolder=true","--preferences.saveDataFolder="+str(tmp)],cwd=tmp,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=190)
        trace=(tmp/"trace").read_bytes()
        assert trace.rstrip().endswith(b"END")
        (OUT/"metal-reference.txt").write_bytes(trace)

if __name__=="__main__":main()
