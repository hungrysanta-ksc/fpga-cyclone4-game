# SPDX-License-Identifier: MIT
"""Exercise both reset branches and the legacy L+R exit on the packed image."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from build_nes_resident1245 import cart,contents
from build_ff3_menu_client import overlay
from check_ff3_menu_cpu import run_case


def check(out,mesen,board,front):
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        data=contents(board)
        menu,labels=overlay(turbo=True,shoulders=True,settle=True)
        assert data[0x1400:].startswith(menu)
        rom=wd/"sink165.sfc"
        rom.write_bytes(cart(data))
        (wd/"menu-labels.json").write_text(json.dumps(labels))
        for action in ("resume","exit"):
            (out/(action+".log")).write_bytes(run_case(wd,mesen,action,shoulders=True))
        assert len(front)==37
        cases={}
        for mode,status in (("valid",64),("empty",64),("stop",64),("late_stop",64),
                            ("short",64),("owner",64),("generation",64),("fault",68),
                            ("cold",72),("inactive",0),("bank",192)):
            packet=bytearray(front)
            if mode=="short":packet.pop()
            if mode=="owner":packet[4]^=1
            if mode=="generation":packet[8]^=1
            lua=wd/"check.lua"
            result=wd/(mode+".txt")
            lua.write_text("""
local mode="%s"
local p={%s}
local cb=emu.callbackType
local n=0
local function read(a)
 if a==0x41040c then return %s end
 if a>=0x400000 then return p[a-0x400000+1] end
 if a==0x6000 then return mode=="empty" and 0 or 1 end
 if a==0x6004 then return #p end
 if a==0x6001 then
  n=n+1
  if mode=="stop" or (mode=="late_stop" and n>=2) then return 128 end
 end
 return 0
end
for _,r in ipairs({{0x6000,0x6005},{0x400000,0x400024},{0x41040c,0x41040c}}) do
 emu.addMemoryCallback(read,cb.read,r[1],r[2])
end
for _,a in ipairs({0x7e2000,0xa000}) do
 emu.addMemoryCallback(function()
  local f=assert(io.open(%s,"w"))
  f:write(string.format("%%x %%d %%d",a,emu.getState().masterClock,n))
  f:close();emu.stop(0)
 end,cb.exec,a,a)
end
"""%(mode,",".join(map(str,packet)),status,json.dumps(result.as_posix())))
            subprocess.run([str(mesen.resolve()),"--testRunner",str(lua),str(rom),
                "--enableStdout","--timeout=30","--doNotSaveSettings","--debug.scriptWindow.allowIoOsAccess=true"],
                cwd=wd,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=45,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
            (out/result.name).write_bytes(result.read_bytes())
            dest,clock,polls=result.read_text().split()
            assert dest==("a000" if mode=="valid" else "7e2000"),mode
            if mode=="late_stop":assert int(polls)==2
            cases[mode]=[dest,int(clock),int(polls)]
        (out/"dispatch.json").write_text(json.dumps(cases,indent=2))


if __name__=="__main__":
    check(*map(Path,sys.argv[1:4]),Path(sys.argv[4]).read_bytes()[8:45])
