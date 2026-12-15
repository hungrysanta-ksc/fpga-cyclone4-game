# SPDX-License-Identifier: MIT
"""First observed rendering-enable write in the local Japanese ROM. No input."""
from snapshot_nes_game1223 import Path,sys,subprocess,tempfile,shutil,sha,ROM_SHA
def run(mesen,game,out):
    assert sha(game)==ROM_SHA
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        shutil.copy(game,wd/"local.nes")
        (wd/"trace.lua").write_text("""
local f=assert(io.open("DIR/trace.txt","w"))
local active=false
emu.addMemoryCallback(function(a,v)
 local s=emu.getState()
 f:write(s.frameCount, " ",s["ppu.scanline"], " ",tostring(s["ppu.cycle"])," ",v,"\\n")
 if (v & 8)~=0 then active=true end
end,emu.callbackType.write,0x2001,0x2001,emu.cpuType.nes,emu.memType.nesMemory)
emu.addEventCallback(function()
 if active or emu.getState().frameCount>=180 then f:close() emu.stop(0) end
end,emu.eventType.endFrame)
""".replace("DIR",wd.as_posix()))
        with (wd/"run.log").open("wb") as log:
            subprocess.run([mesen,"--testRunner",wd/"trace.lua",wd/"local.nes","--timeout=30",
                "--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        text=(wd/"trace.txt").read_text()
        assert any(int(row.split()[-1])&8 for row in text.splitlines())
        out.write_text(text)
        print(text[-160:])

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
