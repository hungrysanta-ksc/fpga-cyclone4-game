# SPDX-License-Identifier: MIT
"""Assert STOP in either half of the first idle delay on the same cart."""
import os,sys,tempfile,subprocess,shutil,json
from pathlib import Path
from chain_nes_epoch1250 import replace
from build_nes_pace1254 import IDLE,idle

CHECK="""
emu.addMemoryCallback(function()
 if started and not idleStop then idleStop=now() end
end,cb.exec,PC54,PC54)
local latched,finished=nil,false
emu.addMemoryCallback(function(_,v)
 if idleStop and v==1 and not latched then latched=now() end
end,cb.write,0x1236,0x1236)
emu.addMemoryCallback(function()
 if not idleStop or finished then return end
 finished=true
 assert(emu.read(0x1236,mt.snesWorkRam)==1)
 local file=assert(io.open(BASE.."stopped","w"))
 file:write(latched-idleStop," ",now()-idleStop);file:close()
 emu.stop(0)
end,cb.exec,0x7e281b,0x7e281b)
"""

def check(src,mesen,pc,hooks=None):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"stop"
        shutil.copytree(src,d)
        script=(d/"test.lua").read_text()
        old=script.split('BASE="',1)[1].split('"',1)[0]
        script=replace(script,old,d.resolve().as_posix()+"/")
        (d/"test.lua").write_text(script+CHECK.replace("PC54",str(pc)))
        boot=d/"970/legacy.lua"
        code=boot.read_text()
        for old,new in (hooks or {"if a==0x6001 then":"if a==0x6001 then if idleStop then return 128 end"}).items():
            code=replace(code,old,new)
        boot.write_text(code)
        with (d/"mesen.log").open("wb") as log:
            p=subprocess.run([str(mesen),"--testRunner",str(d/"test.lua"),str(d/"test.sfc"),
                "--timeout=60","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                cwd=d,stdout=log,stderr=subprocess.STDOUT,timeout=80,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        trace=(d/"init.log").read_text().splitlines()
        assert p.returncode==0 and sum(" poll " in l for l in trace)==1
        assert not any(" first " in l for l in trace)
        lag,halt=map(int,(d/"stopped").read_text().split())
        print(src.name,hex(pc),lag,halt,flush=True)
        assert 0<lag<halt<4096
        return dict(latched=lag,halted=halt)

if __name__=="__main__":
    dest,mesen=map(Path,sys.argv[1:])
    pcs=[IDLE+i for i,v in enumerate(idle()) if v==0xca]
    assert len(pcs)==2
    results={lead:[check(dest/f"cpu01/fast-{lead}",mesen,pc) for pc in pcs] for lead in (6,24)}
    print(results)
    (dest/"idle-stop.json").write_text(json.dumps(results))
