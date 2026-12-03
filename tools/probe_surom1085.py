"""Collect physical bank samples from the local reference emulator, without modifying ROMs."""
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zlib import crc32
from probe_mmc1_1063 import MESEN, ROOT
from prepare_surom1085 import OUT
from check_surom1085 import CASES, FOLDER


def capture(key, path):
    with tempfile.TemporaryDirectory(prefix="cart1085-") as folder:
        temp = Path(folder)
        script = (ROOT/"tests/nes-functional/banks1085.lua").read_text()
        script = script.replace("@OUT@", json.dumps((temp/"events").as_posix()))
        (temp/"probe.lua").write_text(script)
        with (OUT/f"{key}-mesen.log").open("wb") as log:
            subprocess.run([MESEN, "--testRunner", temp/"probe.lua", path, "--timeout=150",
                "--doNotSaveSettings", "--nes.autoConfigureInput=false", "--nes.port1.type=NesController",
                "--debug.scriptWindow.allowIoOsAccess=true", "--preferences.overrideSaveDataFolder=true",
                "--preferences.saveDataFolder="+folder], cwd=temp, stdout=log, stderr=subprocess.STDOUT,
                env=dict(os.environ, DOTNET_ROOT="C:/works/dotnet", DOTNET_ROOT_X64="C:/works/dotnet"),
                timeout=180, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        trace = (temp/"events").read_bytes()
    (OUT/f"{key}.trace").write_bytes(trace)
    lines = trace.decode().splitlines()
    assert lines[-1] == "END 3600"
    hits = {}
    frames = set()
    for line in lines[:-1]:
        kind, address, value, instant = (int(n,16) for n in line.split())
        if kind == 0:
            if address in (0x5101, 0x5104, 0x5130):
                hits.setdefault(f"reg_{address:x}",set()).add(value)
        elif kind == 5:
            frames.add(value)
        else:
            label = {1:"prg_256k",2:"chr_rom_128k",3:"chr_ram_8k",4:"save_8k"}[kind]
            page = value >> {1:18,2:17,3:13,4:13}[kind]
            hits.setdefault(label,set()).add(page)
    return dict(screen_hashes=len(frames), **{k:sorted(v) for k,v in hits.items()})


if __name__ == "__main__":
    results = {}
    for file in sorted(FOLDER.glob("*.nes")):
        name = CASES.get(crc32(file.read_bytes()))
        if name:
            results[name] = capture(name, file)
            print(name,results[name],flush=True)
    assert set(results) == set(CASES.values())
    (OUT/"reference.json").write_text(json.dumps(results,indent=2)+"\n")
