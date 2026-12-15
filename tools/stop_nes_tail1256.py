# SPDX-License-Identifier: MIT
"""Hold STOP between raw columns, during low-byte fill, and before final DMA."""
import json,os,sys,subprocess,tempfile,shutil
from pathlib import Path
from chain_nes_epoch1250 import replace
from replay_nes_pace1254 import AUDIT
from stop_nes_pace1254 import check,IDLE,idle

def inject(src,mesen,n):
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)/"test"
        shutil.copytree(src,wd)
        script=(wd/"test.lua").read_text()
        old=script.split('BASE="',1)[1].split('"',1)[0]
        (wd/"test.lua").write_text(replace(script,old,wd.resolve().as_posix()+"/"))
        p=wd/"970/legacy.lua"
        s="local transferred,cut=0,nil\n"+p.read_text()
        s=replace(s,"log528(\"dma\",dmaLength)", """
log528("dma",dmaLength)
if cut then error("DMA after cancel") end
if packet and pw(8)==1 and pb(0)==3 and regs[0x4301]==24 and dmaLength<=64 then
 transferred=transferred+1
end""")
        s=replace(s,"if a==0x6001 then","""if a==0x6001 then
 if transferred==TARGET and (TARGET<8 or rd(0x1025)==2) then
  cut=cut or emu.getState().masterClock
  return 128
 end""".replace("TARGET",str(n)))
        s=replace(s,"lastStatus=ack[1];", """if cut then
 assert(commits==0 and not visible and ack[1]==0xe4 and rd(0x1236)==1)
 assert(word(0x1248)==commits and word(0x124a)==0 and rd(0x125a+(word(0x1020)==0 and 0 or 1))==0)
 local f=assert(io.open(ROOT.."/canceled","w"))
 f:write(transferred," ",emu.getState().masterClock-cut);f:close()
 emu.stop(0)
end
lastStatus=ack[1];""")
        if n==0:
            # 1259 only. Cancel after the fresh active-video observation,
            # before the first STOP check in the rising-edge wait.
            s=replace(s,"if transferred==0 and (0<8 or rd(0x1025)==2) then","if cut then")
            s=replace(s,"assert(commits==0 and not visible and ack[1]==0xe4 and rd(0x1236)==1)",
                      "assert(commits==1 and completedFrame==1 and word(0x1020)~=0 and ack[1]==0xe4 and rd(0x1236)==1)")
            s+="""
watch(function()
 if not cut and packet and pb(0)==3 and pw(8)==2 then
  transferred=0
  cut=emu.getState().masterClock
 end
end,emu.callbackType.exec,0x7e2e81)
"""
        p.write_text(s)
        with (wd/"mesen.log").open("wb") as log:
            proc=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"test.sfc"),
                "--timeout=120","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=140,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        proof=wd/"970/canceled"
        if proc.returncode or not proof.exists():
            shutil.copytree(wd,src.parent/f"failed-{src.name}-{n}")
            raise RuntimeError((src.name,n,proc.returncode))
        count,elapsed=map(int,proof.read_text().split())
        assert count==n and elapsed>0
        print(src.name,count,elapsed,flush=True)
        return elapsed

def run(root,mesen,lead,trial="cpu01",seam_delay="0"):
    src=root/f"{trial}/0-{lead}"
    # Some arrivals are already blank at $2e7c. Exercise $2e81 on
    # a trace that actually reaches it. Keep the other cuts at zero lag.
    results={}
    if trial=="edge":
        results[0]=inject(root/f"{trial}/{seam_delay}-{lead}",mesen,0)
        results["seam_delay_us"]=int(seam_delay)
    results.update({n:inject(src,mesen,n) for n in (1,7,8)})
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/"idle"
        shutil.copytree(src,d)
        script=d/"test.lua"
        script.write_text(script.read_text()+AUDIT.replace("INJECT","false"))
        results["idle"]=[check(d,mesen,IDLE+i) for i,v in enumerate(idle()) if v==0xca]
    (root/f"stop-{lead}.json").write_text(json.dumps(results))

if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),*sys.argv[4:])
