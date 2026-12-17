# SPDX-License-Identifier: MIT
"""Local game checkpoint at the last idle loop before the 970 NMI."""
from pathlib import Path
import sys,subprocess,tempfile,shutil
from trace_nes_ppu1221 import sha,ROM_SHA,ROOT
LUA="""
local out=assert(io.open("DIR/state.txt","w"))
local last={}
emu.addMemoryCallback(function(a,v)
 last[a]=v
end,emu.callbackType.write,0x4000,0x4017,emu.cpuType.nes,emu.memType.nesMemory)
emu.addEventCallback(function()
 local s=emu.getState()
 if s.frameCount~=969 then return end
 for k,v in pairs(s) do out:write(k," ",tostring(v),"\\n") end
 for k,v in pairs(last) do out:write("io",k," ",v,"\\n") end
 for a=0x8000,0xffff,8192 do out:write("prg",a," ",emu.convertAddress(a,emu.memType.nesMemory,emu.cpuType.nes).address,"\\n") end
 for a=0,0x2fff,1024 do out:write("chr",a," ",emu.convertAddress(a,emu.memType.nesPpuMemory,emu.cpuType.nes).address,"\\n") end
 out:close()
 local function dump(name,kind,start,count)
   local f=assert(io.open("DIR/"..name..".hex","w"))
   for i=start,start+count-1 do f:write(string.format("%02x\\n",emu.read(i,kind))) end
   f:close()
 end
 dump("cpu",emu.memType.nesInternalRam,0,2048)
 dump("wram",emu.memType.nesMemory,0x6000,8192)
 dump("nt",emu.memType.nesPpuMemory,0x2000,4096)
 dump("oam",emu.memType.nesSpriteRam,0,256)
 dump("pal",emu.memType.nesPpuMemory,0x3f00,32)
 emu.stop(0)
end,emu.eventType.endFrame)
"""
def main(out,mesen,game):
    assert sha(game)==ROM_SHA
    out=out.resolve()
    out.mkdir()
    lua=(ROOT/"tests/nes-functional/capture_geometry230.lua").read_text()
    pad=lua[lua.index("local function input"):lua.index("local function screenshot")]
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td)
        shutil.copy(game,wd/"local.nes")
        (wd/"trace.lua").write_text(pad+LUA.replace("DIR",wd.as_posix()),encoding="utf-8")
        with (out/"mesen.log").open("wb") as log:
            subprocess.run([mesen,"--testRunner",wd/"trace.lua",wd/"local.nes","--timeout=100",
                "--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true",
                "--debug.scriptWindow.scriptTimeout=20"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                timeout=125,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        for name in ("state.txt","cpu.hex","nt.hex","wram.hex","oam.hex","pal.hex"):
            shutil.copy(wd/name,out)
if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
