# SPDX-License-Identifier: MIT
"""Replay identical ROMs with extra PPU timestamps. Require identical bus traces."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HOOK="""local stamps={}
local function mark(k)
 if ref then stamps[#stamps+1]=i..","..k..","..(tick()-(i-1)*PERIOD) end
end
bind(wr,0x2116,0x2116,function() mark("address") end)
bind(wr,0x2119,0x2119,function() mark("vram") end)
bind(wr,0x2104,0x2104,function() mark("oam") end)
bind(wr,0x420b,0x420b,function(_,v) mark("dma"..v) end)
bind(wr,0x420c,0x420c,function() mark("hdma") end)
"""


def check(src,mesen,extra=""):
    with tempfile.TemporaryDirectory(prefix="ppu1179-") as tmp:
        wd=Path(tmp)
        shutil.copyfile(src/"pilot.sfc",wd/"pilot.sfc")
        code=re.sub(r'local BASE="[^"]+"','local BASE="'+wd.as_posix()+'/"',(src/"test.lua").read_text())
        # Observe seal in the original callback to preserve its return value.
        code=code.replace("bind(rd,0x6066,0x6066,function()",HOOK+extra+
                          'bind(rd,0x6066,0x6066,function() mark("seal")')
        code=code.replace('save("timing.txt",','save("stamps.txt",table.concat(stamps,"\\n"))\n  save("timing.txt",')
        (wd/"test.lua").write_text(code)
        with (src/"ppu1179.log").open("wb") as log:
            p=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"pilot.sfc"),
                    "--timeout=20","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                    "--debug.scriptWindow.allowIoOsAccess=true"],cwd=wd,stdout=log,stderr=subprocess.STDOUT,
                    timeout=40,creationflags=subprocess.CREATE_NO_WINDOW,
                    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        assert p.returncode==0,src
        for name in ("timing.txt","access.txt"):
            assert (src/name).read_bytes()==(wd/name).read_bytes(),name
        facts=[{},{}]
        for line in (wd/"stamps.txt").read_text().splitlines():
            i,k,t=line.split(",")
            facts[int(i)-1].setdefault(k,[]).append(int(t))
        shutil.copyfile(wd/"stamps.txt",src/"stamps.txt")
        return facts


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("path",type=Path)
    parser.add_argument("mesen",type=Path)
    a=parser.parse_args()
    result={}
    for lead in (6,24):
        key="early"+str(lead)
        cpu=json.loads((a.path/(key+".json")).read_bytes())["cpu"]
        series=check(a.path/key,a.mesen)
        result[key]=[]
        for i,(f,t) in enumerate(zip(series,cpu)):
            # Channel zero also stages WRAM before the map. Only count uploads.
            f["dma1"]=[v for v in f["dma1"] if v>f["address"][0]]
            print(key,i,{k:(len(v),v[0],v[-1]) for k,v in f.items()},flush=True)
            assert f["seal"][-1]<t["map_return"]<f["address"][0]<f["dma1"][0]
            assert f["dma1"][-1]<f["vram"][-1]<t["oam_dma"]==f["dma2"][-1]
            assert t["oam_dma"]<f["oam"][-1]<f["hdma"][-1]<t["show"]<t["ack"]
            assert len(f["dma1"])==[7,3][i] and len(f["oam"])==112
            result[key].append(dict(seal_read=f["seal"][-1],first_address=f["address"][0],
                first_tile=f["dma1"][0],last_vram=f["vram"][-1],last_oam=f["oam"][-1],
                wait_to_map=f["address"][0]-t["map_return"]))
    (a.path/"ppu1179.json").write_text(json.dumps(result,indent=2)+"\n")
