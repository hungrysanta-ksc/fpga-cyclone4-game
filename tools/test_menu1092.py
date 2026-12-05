"""Mesen tests for the shipped 65816 hotkeys. Substitute only the game and cartridge I/O."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
from build_ff3_menu_client import overlay
from check_ff3_menu_cpu import run_case
from prepare_cart1092 import OUT,renderer

MESEN=Path("C:/works/emucap/adapters/mesen2/work/mesen/bin/win-x64/Release/Mesen.exe")


def nes(work):
    for profile,old in (("sx16","nes-ff3-1050"),("tb","nes-compat1070")):
        source=OUT.parent/old/"client"
        game=bytearray((source/"sink165.sfc").read_bytes())
        program=bytes.fromhex((OUT/profile/"sink-program.hex").read_text())
        code,labels=overlay(turbo=True,shoulders=True)
        assert game[:0x13c0]==program[:0x13c0]
        assert program[0x1400:0x1400+len(code)]==code
        # Bombliss has an independent clip helper at $9A40 past the menu.
        assert program[0x1400+len(code):]==game[0x1400+len(code):0x1c00]
        game[0x1400:0x1c00]=program[0x1400:]
        (work/"sink165.sfc").write_bytes(game)
        (work/"menu-labels.json").write_text(json.dumps(labels))
        for mode in ("resume","load","exit","turbo"):
            result=run_case(work,MESEN,mode,shoulders=True)
            (OUT/f"menu-{profile}-{mode}.log").write_bytes(result)
            print(profile,mode,"PASS",flush=True)


def gbc(work):
    # Copy through the last decision instruction, leave relative branches and
    # the actual JMP $A2D0 intact. Mark open/return with 1/0 at the two targets.
    g=(OUT/"renderer/gbc_snes.bin").read_bytes()
    assert g==renderer()
    rom=bytearray((OUT.parent/"nes-ff3-1050/client/sink165.sfc").read_bytes())
    def put(at,b):rom[at:at+len(b)]=b
    assert g[0xcc1:0xcc5]==bytes.fromhex("2200a07e") and g[0x6025:0x6028]==bytes.fromhex("a9018d")
    yes,no=bytes.fromhex("a90160"),bytes.fromhex("a90060")
    put(0xcac,g[0xcac:0xcc1]+yes)
    put(0xcca,no)
    put(0x2007,g[0x6007:0x6025]+yes)
    put(0x22d0,no)
    main=bytearray.fromhex("7818fbc230a2ff1f9ae220")
    inputs=[]
    for entry in (0x8cac,0xa007):
        for active in (0,1):
            for buttons in (0,0x10,0x20,0x30,0x1000,0x1010,0x1020,0x1030,0x31,0x80,0x400,0x3030):
                inputs.append((buttons,active and buttons&0x30==0x30))
                main+=bytes([0xa9,active,0x8d,0x3f,0,0x20,entry&255,entry>>8,0x8d,2,0x60])
    put(0,main+bytes.fromhex("80fe"))
    put(0x7ffc,bytes.fromhex("0080"))
    game=work/"menu.sfc"
    game.write_bytes(rom)
    report=work/"result.txt"
    cases="{"+",".join("{%d,%d}"%(b,ok) for b,ok in inputs)+"}"
    script=work/"gbc.lua"
    script.write_text("local cases="+cases+"\nlocal path="+json.dumps(report.as_posix())+"\n"+"""
local i=1
local function done(s,c) local f=assert(io.open(path,"w"));f:write(s);f:close();emu.stop(c) end
emu.addMemoryCallback(function(a)
 local b=cases[i][1];return a==0x4218 and b&255 or b>>8
end,emu.callbackType.read,0x4218,0x4219)
emu.addMemoryCallback(function(a,v)
 if v~=cases[i][2] then done("FAIL case "..i.." received "..v,1);return end
 if i==#cases then done("PASS GBC both paths "..i,0);return end
 i=i+1
end,emu.callbackType.write,0x6002)
""")
    r=subprocess.run([MESEN,"--testRunner",script,game,"--timeout=15","--doNotSaveSettings",
                      "--enableStdout","--debug.scriptWindow.allowIoOsAccess=true"],
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=65,creationflags=subprocess.CREATE_NO_WINDOW,
                     env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
    outcome=report.read_text() if report.exists() else "Missing result"
    (OUT/"menu-gbc.log").write_bytes(r.stdout+outcome.encode())
    assert not r.returncode and outcome=="PASS GBC both paths 48",outcome
    print(outcome)


if __name__=="__main__":
    with TemporaryDirectory(prefix="buttons1092-") as t:
        gbc(Path(t))
        nes(Path(t))
