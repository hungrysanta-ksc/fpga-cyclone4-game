# SPDX-License-Identifier: MIT
"""Run 970/971, cancel at the last STOP check, then 972/973 on one 65816."""
import tempfile,os,shutil,subprocess,sys
from pathlib import Path
from abort_nes_resume1247 import HOOK
from replay_nes_epoch1250 import cart,contents,P

def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def chain(cpu,wd,mesen,lead,schedule=None,image=None,observer="",timeout=90):
    wd.mkdir()
    for name in ("maps.bin","side.lua","side.bin","queue.lua","queue.bin","dma.lua"):
        shutil.copy(cpu/"970"/name,wd)
    (wd/"test.sfc").write_bytes(image if image is not None else cart(contents(P/"nes-window1248/fit02/inputs")))
    for g in (970,972):
        out=wd/str(g)
        out.mkdir()
        for f in (cpu/str(g)).iterdir():
            if f.suffix in (".bin",".tsv") and f.stem not in ("pair","receipts"):shutil.copy(f,out)
        s=(cpu/str(g)/"legacy.lua").read_text()
        s=replace(s,"lastAck=string.char","if commits==2 then pair_ready=true end;lastAck=string.char")
        s=replace(s,"if (rejected or index>TOTAL)","if rejected ")
        if schedule:s=schedule(g,s)
        (out/"legacy.lua").write_text(s)
    lua=(P/f"nes-window1247/cpu07/stop-{lead}/test.lua").read_text()
    lua=lua[:lua.index('BASE="')]+f'BASE="{wd.resolve().as_posix()}/"'+lua[lua.index('; ENTRY='):]
    hook=replace(HOOK,'CASE2=="stop"','epoch==1')
    hook=replace(hook,'CASE2=="revoke" and 0 or 167','167')
    hook=replace(hook,'local result=assert(io.open(BASE.."after.bin","wb"))',
                 'local result=assert(io.open(BASE..(epoch==1 and "970/" or "972/").."after.bin","wb"))')
    hook=replace(hook,'emu.stop(0)','''if epoch==1 then
  assert(pc==0x9b00)
  epoch=2;migrating=false;verifications=0;pair_ready=false
 else assert(pc==0xa000);emu.stop(0) end''')
    lua=replace(lua,"local function watch(fn","local epoch=1\n"+hook+"local function watch(fn")
    lua=replace(lua,'assert(loadfile(BASE.."legacy.lua"))(BASE,watch,watchEvent)',
        '''for i=1,2 do
 local dir=BASE..(i==1 and "970" or "972")
 local function gate(register)
  return function(fn,...)
   register(function(...) if epoch==i and not migrating then return fn(...) end end,...)
  end
 end
 assert(loadfile(dir.."/legacy.lua"))(dir,gate(watch),gate(watchEvent))
end''')
    lua=replace(lua," if not (canceled and blank"," if migrating then return finish_switch(0x9b00) end\n if not (canceled and blank")
    lua=replace(lua,"   assert(not direct)","   if migrating then return finish_switch(pc) end\n   assert(not direct)")
    if schedule:
        lua=replace(lua,'started=true;log("entry")','recoveryStart=now();started=true;log("entry")')
        lua=replace(lua,'epoch=2;migrating=false','recoveryStart=now();epoch=2;migrating=false')
    (wd/"test.lua").write_text(lua+observer)
    with (wd/"mesen.log").open("wb") as log:
        proc=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"test.sfc"),f"--timeout={timeout}",
            "--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
            "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
            cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=timeout+20,creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
    events=[line.split()[0] for line in (wd/"switch.log").read_text().splitlines()]
    assert not proc.returncode and events==["abort","blank","hdma_off","stop","stop","released",
        "busy","busy","empty","released","entry","grant","verify","second_stop","fallback",
        "grant","verify","resume"],events
    for g in (970,972):
        d=wd/str(g)
        assert (d/"receipts.bin").read_bytes()==(cpu/str(g)/"receipts.bin").read_bytes()
        after=(d/"after.bin").read_bytes()
        assert len(after)==81920
        for gen in (1,2):
            page=(d/f"map-{gen}.bin").read_bytes()
            bank=2-gen
            for base in (bank*4096,bank*4096+8192,16384+32768+bank*16384):
                assert after[base:base+4096]==page,(g,gen,base)
    print(lead,events,flush=True)

if __name__=="__main__":
    cpu,dest,mesen=map(Path,sys.argv[1:])
    dest.mkdir()
    for lead in (6,24):
        with tempfile.TemporaryDirectory() as tmp:
            case=Path(tmp)/str(lead)
            try:chain(cpu,case,mesen,lead)
            finally:shutil.copytree(case,dest/str(lead))
