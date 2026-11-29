"""Measure mapper register use and translated address pins in the two supplied MMC5 images."""
import json
import os
import subprocess
import tempfile
import zlib
from pathlib import Path

from probe_mmc1_1063 import MESEN, ROOT

OUT = ROOT.parent / "probes/nes-exrom1072"
GAMES = {
    "tenchi2": ("Tenchi o Kurau 2 - Shokatsu Koumei Den (K).nes", 0xf0bb7202),
    "voyage": ("Daikoukai Jidai (K28).nes", 0x806521a1),
}


def probe(key):
    name, crc = GAMES[key]
    rom = Path.home() / "Downloads/test" / name
    data = rom.read_bytes()
    assert zlib.crc32(data) == crc
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="exrom1072-") as temp:
        d = Path(temp)
        script = (ROOT/"tests/nes-functional/exrom1072.lua").read_text()
        for key_name,filename in (("@BUS@","bus"),("@OUT@","rows")):
            script=script.replace(key_name,json.dumps((d/filename).as_posix()))
        (d/"trace.lua").write_text(script)
        with (OUT/(key+".log")).open("wb") as log:
            subprocess.run([MESEN, "--testRunner", d/"trace.lua",rom,"--timeout=180","--doNotSaveSettings",
               "--nes.autoConfigureInput=false","--nes.port1.type=NesController","--debug.scriptWindow.allowIoOsAccess=true",
               "--preferences.overrideSaveDataFolder=true","--preferences.saveDataFolder="+temp],cwd=d,
               env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),
               stdout=log,stderr=subprocess.STDOUT,timeout=205,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        (OUT/(key+".trace")).write_bytes((d/"bus").read_bytes())
        (OUT/(key+".summary")).write_bytes((d/"rows").read_bytes())
        assert (OUT/(key+".summary")).read_text().splitlines()[-1]=="END 3600"

if __name__=="__main__":
    for key in GAMES:
        probe(key)
