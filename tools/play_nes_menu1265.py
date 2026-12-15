# SPDX-License-Identifier: MIT
"""Run m3nu through real SNES pad input with the ARM as its directory server."""
import os,sys,subprocess,tempfile,shutil,time,json
from pathlib import Path
from arm_nes_menu1265 import Directory

WATCH=r"""
local dir='@ROOT@/'
local f=assert(io.open(dir..'trace.csv','w'))
local function log(kind,v)
 local st=emu.getState()
 f:write(string.format('%s,%d,%d,%d\n',kind,v,st.frameCount,st.masterClock))
 f:flush()
end
local box,ram={},{}
local function bytes(t,start,n)
 local s={}
 for i=start,start+n-1 do s[#s+1]=string.char(t[i] or 0) end
 return table.concat(s)
end
local cb=emu.callbackType
local cfg=assert(io.open(dir..'cfg','rb')):read('*a')
for i=1,#cfg do ram[0xff00ff+i]=cfg:byte(i) end
local reads=0
local function rdr(a,v)
 if a>=0xc20006 and a<0xc20012 then reads=reads+1 end
 return ram[a] or 0
end
emu.addMemoryCallback(rdr,cb.read,0xc10000,0xc100ff)
emu.addMemoryCallback(rdr,cb.read,0xc20000,0xc200ff)
emu.addMemoryCallback(rdr,cb.read,0xff0000,0xff11ff)
emu.addMemoryCallback(function(a,v) ram[a]=v end,cb.write,0xff0000,0xff00ff)
local last=0
emu.addMemoryCallback(function(a,v) last=v;log("screen",v) end,cb.write,0x2100)
local reply,ready=85,0
emu.addMemoryCallback(function(a,v)
 box[a]=v
 if a~=0x2a00 or v==0 then return end
 log('request',v)
 local q=assert(io.open(dir..v..'.req','wb'))
 q:write(bytes(box,0x2a00,32),bytes(ram,0xff0000,256));q:close()
 local r
 repeat r=io.open(dir..v..'.out','rb') until r
 local data=r:read('*a');r:close()
 reply=data:byte(1)
 ready=emu.getState().masterClock+string.unpack('<I4',data,514)
 log('reply',reply)
 if v==10 then
  for i=0,255 do
   ram[0xc10000+i]=data:byte(2+i)
   ram[0xc20000+i]=data:byte(258+i)
  end
 elseif v==1 then log('selected',reads);emu.stop(0) end
end,cb.write,0x2a00,0x2a1f)
emu.addMemoryCallback(function(a,v) if emu.getState().masterClock<ready then return 0 end;return reply end,cb.read,0x2a02)
emu.addMemoryCallback(function(a,v) if v~=0 or emu.getState().frameCount==42 then log('joy',v) end end,cb.read,0x804218,0x804219)
local frame=0
emu.addEventCallback(function()
 local keys={down=frame>=43 and frame<=46,a=frame>=65 and frame<=69}
 emu.setInput(keys,0)

end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=emu.getState().frameCount
 if frame%20==0 then log("pc",emu.getState()["cpu.pc"]);log('reads',reads) end
 if frame==38 or frame==60 then
  log('brightness',last)
  local pixels=emu.getScreenBuffer()
  local out=assert(io.open(dir..frame..'.rgb','wb'))
  for i=1,#pixels do local v=pixels[i];out:write(string.char((v>>16)&255,(v>>8)&255,v&255)) end
  out:close()
  local m=assert(io.open(dir..frame..'.bin','wb'))
  for i=0,65535 do m:write(string.char(emu.read(i,emu.memType.snesVideoRam))) end
  m:close()
 end
 if frame>135 then emu.stop(2) end
end,emu.eventType.endFrame)
"""

def serve(a,wd,p):
    start=time.monotonic()
    delays=[]
    for cmd in (10,1):
        f=wd/f"{cmd}.req"
        while not f.exists() or f.stat().st_size!=288:
            assert p.poll() is None and time.monotonic()-start<40,cmd
            time.sleep(.003)
        request=f.read_bytes()
        print(cmd,request[:20].hex(),request[32:40],flush=True)
        before=(3*a.cost+a.wire)
        reply=a.dispatch(request)
        delay=(((3*a.cost+a.wire)-before)*21477272+83999999)//84000000
        delays.append(delay)
        print(reply,a.commands,a.cart[131072:131104],flush=True)
        tmp=wd/"tmp"
        tmp.write_bytes(bytes([reply])+a.cart[65536:65792]+a.cart[131072:131328]+delay.to_bytes(4,"little"))
        tmp.rename(wd/f"{cmd}.out")
    assert p.wait(timeout=30)==0
    assert a.commands==[(18,33),(12,0),(18,66),(12,0)] and not a.remaining
    assert a.samples==2048 and a.visual==2048
    result=dict(profile=a.selection(),cmd=a.commands,reads=a.samples,checks=a.visual//4,
                calls=a.log,spi=dict(a.bus),interrupts=len(a.interrupts),delay=delays)
    (wd/"selection.json").write_text(json.dumps(result,indent=2))
    print(result,flush=True)

def run(src,mesen,dest):
    a=Directory(src)
    try:a.release()
    finally:print("release",a.bus,a.log,a.cs,a.visual)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"cfg").write_bytes(a.cart[0x3f0100:0x3f01b5])
        (wd/"menu.sfc").write_bytes(bytes(a.cart[:65536])*2)
        (wd/"menu.lua").write_text(WATCH.replace("@ROOT@",wd.as_posix()))
        try:
            with (wd/"boot.log").open("wb") as f:
                p=subprocess.Popen([str(mesen),"--testRunner",str(wd/"menu.lua"),str(wd/"menu.sfc"),"--timeout=60",
                    "--doNotSaveSettings","--enableStdout","--snes.port1.type=SnesController","--snes.disableFrameSkipping=true",
                    "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                    cwd=wd,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
                    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
                try:serve(a,wd,p)
                finally:
                    if p.poll() is None:p.kill();p.wait()
        finally:
            print(a.commands,a.bus,a.cs,a.box[:20],a.log)
            shutil.copytree(wd,dest)

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
