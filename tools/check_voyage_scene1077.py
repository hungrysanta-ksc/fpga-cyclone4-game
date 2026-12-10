"""Search an independent game run for the rendered tile/attribute layout in the user's slot."""
from pathlib import Path
import json
import os
import subprocess
import tempfile
import zlib

from probe_mmc1_1063 import MESEN
from prepare_voyage1077 import OUT
from probe_exrom1072 import GAMES

def compare():
    rom=Path.home()/'Downloads/test'/GAMES['voyage'][0]
    assert zlib.crc32(rom.read_bytes())==GAMES['voyage'][1]
    slot=next((Path.home()/'Downloads').glob('806521a1-140000-1a-Daikoukai .nsv')).read_bytes()
    assert zlib.crc32(slot[36:])==int.from_bytes(slot[28:32],'little')
    with tempfile.TemporaryDirectory(prefix='voyage-scene-') as tmp:
        tmp=Path(tmp)
        (tmp/'slot.bin').write_bytes(slot[36:])
        script="""local f=assert(io.open(@SLOT@,"rb"));local slot=f:read("*a");f:close()
local out=assert(io.open(@OUT@,"w"))
local m=emu.memType;local frame=0;local best=10000;local banks={}
for i=0,11 do banks[i]=0 end
emu.addMemoryCallback(function(a,v) banks[a-0x5120]=v end,emu.callbackType.write,0x5120,0x512b)
emu.addEventCallback(function() emu.setInput({start=frame>200 and frame%241<5,a=frame>310 and frame%97<5},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame%3==0 then
  local nt,ex,obj=0,0,0
  for i=0,959 do
    if emu.read(i,m.nesNametableRam)~=slot:byte(1+1249*8+i) then nt=nt+1 end
    if emu.read(i,m.nesMapperRam)~=slot:byte(1+97*8+i) then ex=ex+1 end
  end
  for i=0,255 do if emu.read(i,m.nesSpriteRam)~=slot:byte(1+65*8+i) then obj=obj+1 end end
  local score=nt+ex+obj
  if score<best or score==0 then
    best=score
    out:write(string.format("%d %d %d %d",frame,nt,ex,obj))
    for i=0,11 do out:write(string.format(" %02x",banks[i])) end
    out:write("\\n");out:flush()
  end
 end
 if frame==3600 then out:write("END\\n");out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
        script=script.replace('@SLOT@',json.dumps((tmp/'slot.bin').as_posix())).replace('@OUT@',json.dumps((tmp/'scene.txt').as_posix()))
        (tmp/'scene.lua').write_text(script)
        with (OUT/'mesen.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',tmp/'scene.lua',rom,'--timeout=180','--doNotSaveSettings',
                 '--nes.autoConfigureInput=false','--nes.port1.type=NesController','--debug.scriptWindow.allowIoOsAccess=true',
                 '--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+str(tmp)],cwd=tmp,
                 stdout=log,stderr=subprocess.STDOUT,timeout=205,check=True,
                 env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                 creationflags=subprocess.CREATE_NO_WINDOW)
        rows=(tmp/'scene.txt').read_bytes()
        assert rows.splitlines()[-1]==b'END'
        (OUT/'scene.txt').write_bytes(rows)

if __name__=='__main__':
    compare()
