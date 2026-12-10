"""Compare the stable Voyage opening after normalizing each renderer's color indices."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

from prepare_voyage1073 import ROOT
from probe_exrom1072 import GAMES
from probe_mmc1_1063 import MESEN

OUT=ROOT.parent/'probes/nes-exrom1073'


def reference():
    name,crc=GAMES['voyage']
    rom=Path.home()/'Downloads/test'/name
    assert zlib.crc32(rom.read_bytes())==crc
    with tempfile.TemporaryDirectory(prefix='voyage-screen-') as temp:
        d=Path(temp)
        script=d/'screen.lua'
        script.write_text("local dir="+json.dumps(d.as_posix()+"/")+"\n"+"""local n=0
emu.addEventCallback(function()
 n=n+1
 if n==50 or n==55 then
   local screen=emu.getScreenBuffer()
   local lut,nextColor={},0
   local bytes={}
   for i=8*256+1,232*256 do
     local col=screen[i]
     if lut[col]==nil then lut[col]=nextColor;nextColor=nextColor+1 end
     bytes[#bytes+1]=string.char(lut[col])
   end
   local f=assert(io.open(dir.."screen"..n,"wb"))
   f:write(table.concat(bytes));f:close()
 end
 if n==55 then emu.stop(0) end
end,emu.eventType.endFrame)
""")
        OUT.mkdir(exist_ok=True)
        with (OUT/'reference.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',script,rom,'--timeout=90','--doNotSaveSettings',
                            '--debug.scriptWindow.allowIoOsAccess=true','--preferences.overrideSaveDataFolder=true',
                            '--preferences.saveDataFolder='+temp],cwd=d,stdout=log,stderr=subprocess.STDOUT,
                           env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                           timeout=110,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        frame=(d/'screen50').read_bytes()
        assert len(frame)==57344 and len(set(frame))>=3 and frame==(d/'screen55').read_bytes()
        (OUT/'reference.pixels').write_bytes(frame)


def compare():
    expected=(OUT/'reference.pixels').read_bytes()
    raw=(OUT/'core.pixels').read_bytes()
    assert len(raw)==len(expected)==57344
    colors={}
    result=bytes(colors.setdefault(c,len(colors)) for c in raw)
    mismatches=sum(a!=b for a,b in zip(expected,result))
    print(f'Opening pixels={len(raw)} reference colors={len(set(expected))} core colors={len(colors)} mismatches={mismatches}')
    if mismatches: raise ValueError(f"Opening differs at {mismatches} pixels")
    return dict(frame=55, width=256, height=224, normalized_colors=len(colors), mismatches=mismatches)

if __name__=='__main__':
    reference() if sys.argv[1:]==['reference'] else compare()
