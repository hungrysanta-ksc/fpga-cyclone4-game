# SPDX-License-Identifier: MIT
"""Boot the verified menu payload as a HiROM and observe the first PPU enable."""
import os,sys,subprocess,tempfile,shutil
from pathlib import Path
from arm_nes_live1264 import lab

WATCH="""
local f=assert(io.open('menu.csv','w'))
local last=0
local function row(name,v)
 local s=emu.getState()
 f:write(string.format('%s,%s,%d,%d,%d,%x\\n',name,v,s.frameCount,s['ppu.scanline'],s.masterClock,s['cpu.pc'] or 0))
 f:flush()
end
local dma=0
-- Supply the BASE mailbox only. The directory handler is outside this test.
local cmd=0
emu.addMemoryCallback(function(a,v) cmd=v;row("cmd",v) end,emu.callbackType.write,0x2a00)
emu.addMemoryCallback(function(a,v) return cmd==27 and 0xaa or 0x55 end,emu.callbackType.read,0x2a02)
emu.addMemoryCallback(function(a,v)
 row('screen',v)
 last=v
end,emu.callbackType.write,0x2100,0x2100)
emu.addMemoryCallback(function(a,v) dma=dma+1 end,emu.callbackType.write,0x420b,0x420b)
emu.addMemoryCallback(function(a,v) row('reset',0) end,emu.callbackType.exec,0xff02)
emu.addEventCallback(function()
 local st=emu.getState()
 if st.frameCount%10==0 then row("frame",dma) end
 if last==15 and dma>0 then
  row("visible",dma)
  emu.stop(0)
 elseif st.frameCount>180 then emu.stop(1) end
end,emu.eventType.endFrame)
"""

def run(dest,mesen):
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"menu.sfc").write_bytes(lab.MENU*2)
        (wd/"menu.lua").write_text(WATCH.replace("'menu.csv'",repr((wd/"menu.csv").as_posix())))
        with (wd/"boot.log").open("wb") as f:
            p=subprocess.run([str(mesen),"--testRunner",str(wd/"menu.lua"),str(wd/"menu.sfc"),"--timeout=60",
                "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=90,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        shutil.copytree(wd,dest)
        assert p.returncode==0 and "visible," in (dest/"menu.csv").read_text()

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
