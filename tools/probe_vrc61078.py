"""Trace the game's VRC6a register writes and Mesen's CPU/PPU bank translations."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import zlib
from probe_mmc1_1063 import MESEN, ROOT

OUT=ROOT.parent/'probes/nes-vrc61078'
ROM=Path.home()/'Downloads/test/Akumajou Densetsu.nes'

def probe():
    raw=ROM.read_bytes()
    assert raw[:16]==bytes.fromhex('4e45531a101080100000000000000000') and len(raw)==393232 and zlib.crc32(raw)==0x871fd397
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        script=(ROOT/'tests/nes-functional/vrc61078.lua').read_text()
        script=script.replace('@BUS@',json.dumps((d/'bus').as_posix())).replace('@OUT@',json.dumps((d/'rows').as_posix()))
        (d/'trace.lua').write_text(script)
        with (OUT/'mesen.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',d/'trace.lua',ROM,'--timeout=180','--doNotSaveSettings',
               '--nes.autoConfigureInput=false','--nes.port1.type=NesController','--debug.scriptWindow.allowIoOsAccess=true',
               '--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+temp],cwd=d,
               env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
               stdout=log,stderr=subprocess.STDOUT,timeout=205,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        (OUT/'mapper.trace').write_bytes((d/'bus').read_bytes())
        (OUT/'frames.txt').write_bytes((d/'rows').read_bytes())
        assert (OUT/'frames.txt').read_text().splitlines()[-1]=='END 3600'
        print(hex(zlib.crc32(raw)))

if __name__=='__main__':
    probe()
