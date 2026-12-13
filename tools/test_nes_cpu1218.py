# SPDX-License-Identifier: MIT
"""Fault the actual queue reader before its irreversible $601c write."""
import os
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from replay_nes_service1218 import ROOT,Queue
from receiver_nes1205 import image

CASES=("stop_wait","bad_length","second_read","stale","stop_publish")
SCRIPT="""
local cb=emu.callbackType
local reads,writes,published=0,0,false
emu.addMemoryCallback(function(a)
 if a==0x6001 then
  if mode=="stop_wait" or (mode=="stop_publish" and writes==12) then return 128 end
  return 0
 elseif a==0x6000 then return 1
 elseif a==0x6004 then return mode=="bad_length" and 36 or 37
 elseif a==0x6005 then return 0 end
end,cb.read,0x6000,0x6005)
emu.addMemoryCallback(function(a)
 reads=reads+1
 local v=bytes[a-0x400000+1]
 if (mode=="second_read" and reads==74) or (mode=="stale" and a==0x400008) then return v~1 end
 return v
end,cb.read,0x400000,0x400024)
emu.addMemoryCallback(function(a)
 if a==0x601c or a==0x6062 then published=true end
 if a>=0x6010 and a<=0x601b then writes=writes+1 end
 if a==0x606b then
  local f=assert(io.open(path,"w"))
  f:write(reads," ",writes," ",published and 1 or 0)
  f:close();emu.stop(0)
 end
end,cb.write,0x6010,0x606b)
"""


def test(out,mesen):
    out.mkdir()
    service=lambda c,require: Queue.service(SimpleNamespace(prime=True),c,require)
    rom,_=image(True,True,True,True,service)
    packet=bytes.fromhex((ROOT/"output.txt").read_text().splitlines()[0])[1:38]
    with tempfile.TemporaryDirectory(prefix="queue1218-") as tmp:
        d=Path(tmp)
        (d/"test.sfc").write_bytes(rom)
        for case,expected in zip(CASES,("0 0 0","0 0 0","74 0 0","74 0 0","74 12 0"),strict=True):
            src="local mode="+json.dumps(case)+"\nlocal bytes={"+",".join(map(str,packet))+"}\n"
            src+="local path="+json.dumps((d/case).as_posix())+"\n"
            (d/"test.lua").write_text(src+SCRIPT)
            with (out/(case+".log")).open("wb") as f:
                subprocess.run([mesen,"--testRunner",d/"test.lua",d/"test.sfc",
                  "--timeout=12","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                  "--debug.scriptWindow.allowIoOsAccess=true"],cwd=d,stdout=f,stderr=subprocess.STDOUT,
                  check=True,timeout=25,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",
                                                DOTNET_ROOT_X64="C:/works/dotnet"))
            assert (d/case).read_text()==expected,case
    (out/"results.json").write_text(json.dumps(CASES))


if __name__=="__main__":
    test(*map(Path,sys.argv[1:]))
