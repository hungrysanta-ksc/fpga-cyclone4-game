"""Collect stable, visible PPUMASK rows from the unmodified game after menu input."""
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zlib import crc32
from PIL import Image
from prepare_compat1070 import OUT
from probe_mmc1_1063 import MESEN
from probe_mixed1067 import CASES


def run():
    name,checksum=CASES[1]
    rom=Path.home()/"Downloads/test"/name
    assert crc32(rom.read_bytes())==checksum
    with tempfile.TemporaryDirectory(prefix="tetris1070-") as scratch:
        d=Path(scratch)
        script=d/"stage.lua"
        script.write_text("local dir="+json.dumps(d.as_posix())+"\n"+r"""
local frame=0
local lastmask=0
local events=assert(io.open(dir..'/events.txt','w'))
emu.addMemoryCallback(function(a,v)
 local s=emu.getState()
 events:write(string.format('%d %d %d %02x\n',frame,s['ppu.scanline'],s['ppu.cycle'],v))
 lastmask=v
end,emu.callbackType.write,0x2001,0x2001)
emu.addEventCallback(function()
 local t=frame
 emu.setInput({start=(t==300 or t==490 or t==680 or t==870),
               a=t>=320 and t<1500 and t%65<3},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if frame%150==0 and frame>0 then
 local f=assert(io.open(dir..'/'..frame..'.rgb','wb'));local out={}
 for _,v in ipairs(emu.getScreenBuffer()) do out[#out+1]=string.char(v>>16&255,v>>8&255,v&255) end
 f:write(table.concat(out));f:close()
 end
 frame=frame+1
 if frame==1801 then events:close();emu.stop(0) end
end,emu.eventType.endFrame)
""",encoding="utf8")
        with (OUT/"stage-reference.log").open("wb") as log:
            subprocess.run([MESEN,"--testRunner",script,rom,"--timeout=100","--doNotSaveSettings",
                            "--nes.autoConfigureInput=false","--nes.port1.type=NesController",
                            "--preferences.overrideSaveDataFolder=true","--preferences.saveDataFolder="+scratch,
                            "--debug.scriptWindow.allowIoOsAccess=true"],cwd=d,env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
        (OUT/"stage-mask.trace").write_bytes((d/"events.txt").read_bytes())
        sheet=Image.new("RGB",(4*128,3*120))
        for i,n in enumerate(range(150,1801,150)):
            im=Image.frombytes("RGB",(256,240),(d/f"{n}.rgb").read_bytes())
            sheet.paste(im.resize((128,120)),((i%4)*128,(i//4)*120))
        sheet.save(OUT/"stage-contact.png")

if __name__=="__main__":run()
