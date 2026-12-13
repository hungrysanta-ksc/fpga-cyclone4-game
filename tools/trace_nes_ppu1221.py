# SPDX-License-Identifier: MIT
"""Record CPU bus operations in the actual 230 workload's blanking intervals."""
from pathlib import Path
import sys, subprocess, tempfile, shutil
from run_nes_geometry230 import sha, ROM_SHA, ROOT

LUA="""
local out=assert(io.open("bus.tsv","w"))
local active=0
local scans=0
local function nearEnd()
 scans=scans+1
 if active==0 and scans%128==0 then
  local s=emu.getState()
  if s['ppu.scanline']>=229 then active=s.frameCount end
 end
end
local function record(k)
 return function(a,v)
  if active<905 or active>975 then return end
  local s=emu.getState()
  local p=a>=0x8000 and emu.convertAddress(a,emu.memType.nesMemory,emu.cpuType.nes).address or -1
  out:write(table.concat({active,s.masterClock,s['ppu.scanline'],s['ppu.cycle'],k,a,v,p,s['apu.dmc.currentAddr'],s['apu.dmc.bytesRemaining']},' '),'\\n')
 end
end
local types={emu.callbackType.exec,emu.callbackType.read,emu.callbackType.write}
emu.addEventCallback(function()
 local s=emu.getState()
 local f=s.frameCount
 if f==904 then
  emu.addMemoryCallback(nearEnd,emu.callbackType.read,0,8191,emu.cpuType.nes,emu.memType.nesPpuMemory)
  for k,v in ipairs(types) do emu.addMemoryCallback(record(k),v,0,65535,emu.cpuType.nes,emu.memType.nesMemory) end
 end
 if f>=905 and f<=975 then
  active=f
  out:flush()
 end
 if f==976 then active=0;out:close();emu.stop(0) end
end,emu.eventType.endFrame)
emu.addEventCallback(function() active=0 end,emu.eventType.startFrame)
"""

def main(game,mesen,out):
    assert sha(game)==ROM_SHA
    out=out.resolve()
    out.mkdir()
    original=(ROOT/"tests/nes-functional/capture_geometry230.lua").read_text()
    pad=original[original.index("local function input"):original.index("local function screenshot")]
    with tempfile.TemporaryDirectory() as td:
        wd=Path(td)
        shutil.copy(game,wd/"local.nes")
        (wd/"trace.lua").write_text(pad+LUA.replace("bus.tsv",(wd/"bus.tsv").as_posix()))
        with (out/"mesen.log").open("wb") as log:
            subprocess.run([mesen,"--testRunner",wd/"trace.lua",wd/"local.nes","--timeout=360",
                "--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true",
                "--debug.scriptWindow.scriptTimeout=20"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                timeout=385,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        shutil.copy(wd/"bus.tsv",out)
    print(sha(out/"bus.tsv"))

if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
