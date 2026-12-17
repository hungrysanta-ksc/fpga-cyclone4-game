# SPDX-License-Identifier: MIT
"""Check the exact board menu image and inject WRAM errors in the recovery decoder."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
from build_ff3_menu_client import overlay
from check_ff3_menu_cpu import run_case


def boot(wd, mesen, image, where):
    (wd/"test.sfc").write_bytes(image)
    code = """
local file = assert(io.open("stamp","w"))
local count=0
local where=@WHERE@
for _,a in ipairs({0x8000,0x8035,0x8050,0x8106,0x7e2000}) do
 emu.addMemoryCallback(function()
  file:write(string.format("%x %d\\n",a,emu.getState().masterClock))
  file:flush()
  if a==0x8050 then
   count=count+1
  end
  if (a==0x8035 and where>0 and where<0x2380) or (a==0x8050 and count==2 and where>=0x2380) then
    local mem=emu.memType.snesWorkRam
    emu.write(where,emu.read(where,mem)~1,mem)
  end
  if a==0x8106 then emu.stop(0) end
 end,emu.callbackType.exec,a,a)
end
emu.addMemoryCallback(function()
 file:write("poll ",emu.getState().masterClock);file:close();emu.stop(0)
end,emu.callbackType.read,0x6000,0x6000)
"""
    (wd/"a.lua").write_text(code.replace("@WHERE@",str(where)).replace('"stamp"',json.dumps((wd/"stamp").as_posix())))
    subprocess.run([str(mesen),"--testRunner",str(wd/"a.lua"),str(wd/"test.sfc"),
                    "--timeout=30","--doNotSaveSettings","--debug.scriptWindow.allowIoOsAccess=true"],
                   cwd=wd,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=45,
                   env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
    trace=(wd/"stamp").read_text()
    print(hex(where),trace)
    assert [s.split()[0] for s in trace.splitlines()]==["8000","8035"]+([] if 0<where<0x2380 else ["8050","8050"])+(
        ["8106"] if where else ["7e2000","poll"])
    return trace


def check(out, mesen, board, recovery):
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        data=bytes.fromhex((board/"sink-program.hex").read_text())
        menu,labels=overlay(turbo=True,shoulders=True,settle=True)
        assert len(data)==0x1c00 and data[0x1400:].startswith(menu)
        image=bytearray([255])*32768
        image[:0x1c00]=data
        image[0x7fc0:]=data[0x13c0:0x1400]
        image[0x13c0:0x1400]=bytes([255])*64
        (wd/"sink165.sfc").write_bytes(image)
        (wd/"menu-labels.json").write_text(json.dumps(labels))
        for action in ("resume","exit"):
            (out/(action+".log")).write_bytes(run_case(wd,mesen,action,shoulders=True))
        image=bytearray(recovery.read_bytes())
        image[0x7ffc:0x7ffe]=b"\x00\x80"
        for address in (0,0x2000,0x2b00,0x367f):
            (out/f"stamp-{address}").write_text(boot(wd,mesen,image,address))


if __name__=="__main__":
    check(*map(Path,sys.argv[1:5]))
