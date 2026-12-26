# SPDX-License-Identifier: MIT
from play_fps1408 import *
import subprocess,tempfile,os
from probe_mmc1_1063 import MESEN

def run(n):
    root=OUT/'power'
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='nes1408-') as d:
        f=Path(d)/'trial.lua'
        f.write_text(("""local n=0
local init=false
emu.addMemoryCallback(function()
 if init then return end
 init=true
 if @CPU@ then for i=0,2047 do emu.write(i,255,emu.memType.nesInternalRam) end end
 if @RAM@ then for i=0,8191 do emu.write(i,255,emu.memType.nesSaveRam) end end
end,emu.callbackType.exec,0x8000,0xffff)
emu.addEventCallback(function()
 n=n+1
 if n==600 then
  local o=assert(io.open("""+json.dumps((Path(d)/'result.png').as_posix())+""",'wb'))
  o:write(emu.takeScreenshot())
  o:close()
  emu.stop(0)
 end
end,emu.eventType.endFrame)
""").replace("@CPU@",str(n in (5,7)).lower()).replace("@RAM@",str(n in (6,7)).lower()))
        options=[[],['--nes.ramPowerOnState=AllOnes'],['--nes.ramPowerOnState=Random'],['--nes.disableGameDatabase=true'],['--nes.region=Pal'],[],[],[]][n]
        with (root/(str(n)+'.log')).open('wb') as log:
            proc=subprocess.run([MESEN,'--testRunner',f,rom('jp'),'--timeout=50','--doNotSaveSettings','--debug.scriptWindow.allowIoOsAccess=true','--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+d,*options],stdout=log,stderr=subprocess.STDOUT,cwd=d,env=os.environ.copy(),timeout=75,creationflags=subprocess.CREATE_NO_WINDOW)
            if (Path(d)/"result.png").exists(): (root/(str(n)+".png")).write_bytes((Path(d)/"result.png").read_bytes())
            else: print("EXIT",proc.returncode,flush=True)
        print(n,(root/(str(n)+'.png')).stat().st_size if (root/(str(n)+'.png')).exists() else 'error',flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(2) as pool:list(pool.map(run,range(8)))
