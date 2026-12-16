# SPDX-License-Identifier: MIT
"""Exercise the assembled direct receiver from its list entry in Mesen."""
from play_nes_launch1266 import cart,contents,Path,sys,tempfile,subprocess

LUA=r"""
local output=assert(io.open("ROOT/check.txt","w"))
local op=emu.callbackType
local done=false
local function trace(...)
 local s=emu.getState()
 output:write(s.masterClock," ",s["ppu.scanline"]," ",table.concat({...}," "),"\n")
 output:flush()
end
local function finish(result)
 if not done then
   done=true
   trace(result)
   emu.stop(0)
 end
end
local function hook(kind,a,b,fn)
 emu.addMemoryCallback(function(...)
   if done then return 0 end
   local ok,r=pcall(fn,...)
   if not ok then finish(tostring(r));return 0 end
   return r
 end,kind,a,b)
end
local now,prior,corrupt=NOW,PRIOR,BAD
local entries={3,1,0,now,prior,0}
local n=0
local echo=0
hook(op.read,0x428000,0x4280ff,function(a)
 local offset=a%128
 local v=assert(entries[1+offset//2])
 if a==0x428086 and corrupt==1 then v=v ~ 1 end
 return (v>>(8*(offset%2)))&255
end)
hook(op.read,0x6060,0x606e,function(a)
 if a==0x6060 or a==0x606e then return 1 end
 if a==0x606c then
   trace("status",n)
   if corrupt==2 or n~=16+4*math.max(now,prior) then return 0 end
   return 1
 end
 return 0
end)
hook(op.read,0x42a000,0x42a7ff,function(a)
 assert(a==0x42a000+n and n<16+4*math.max(now,prior),"extra DMA")
 n=n+1;return 0
end)
hook(op.write,0x420b,0x420b,function(a,v) trace("dma",v) end)
hook(op.write,0x6060,0x6073,function(a,v)
 if a==0x606b then finish("abort")
 elseif a>=0x6070 then
  assert(a==0x6070+echo and v==(echo==0 and 3 or 0))
  echo=echo+1
 elseif a==0x6062 then
  assert(v==1 and echo==4 and n==16+4*math.max(now,prior))
  finish("ack")
 end
end)
emu.addEventCallback(function()if emu.getState().frameCount>8 then finish("timeout")end end,emu.eventType.endFrame)
"""

def run(root,mesen,version,now,old,bad):
    d=root.parent/"nes-window1266/fit03" if version==1266 else root/"fit04"
    rom=bytearray(cart(contents(d/"inputs")))
    # RESET fixture initializes the CPU and DMA registers normally primed
    # by the queue and map consumer. No edits to $a000..$a7ff.
    init=bytearray.fromhex("78 18 fb c2 30 a2 ff 1f 9a a9 00 00 5b")
    for adr,val in [(0x46,3),(0x48,0),(0x4c,0),(0x74,0),(0xaa,old),(0xae,0x1400),
                    (0x4340,0x1801),(0x4342,0xa000),(0x4344,0x42)]:
        init+=b"\xa9"+val.to_bytes(2,"little")+b"\x8d"+adr.to_bytes(2,"little")
    init+=bytes.fromhex("e2 20 a9 80 8d 15 21 8d 00 21 4c ef a1")
    assert rom[0x21ef:0x21f4]==bytes.fromhex("e2 20 ad 60 60")
    rom[:len(init)]=init
    rom[0x7ffc:0x7ffe]=b"\x00\x80"
    name=f"{version}-{now}-{old}-{bad}"
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"test.lua").write_text(LUA.replace("ROOT",wd.as_posix()).replace("NOW",str(now)).replace("PRIOR",str(old)).replace("BAD",str(bad)))
        (wd/"test.sfc").write_bytes(rom)
        with (root/(name+".log")).open("wb") as log:
            ret=subprocess.run([mesen,"--testRunner",wd/"test.lua",wd/"test.sfc","--timeout=15","--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true"],
                                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=35,creationflags=subprocess.CREATE_NO_WINDOW)
        trace=(wd/"check.txt").read_text()
        (root/(name+".txt")).write_text(trace)
        print(name,trace.strip().replace("\n"," / "),flush=True)
        assert ret.returncode==0
        if bad or max(old,now)>32 or (version==1266 and not old and not now):
            assert trace.strip().endswith("abort")
        else:
            assert trace.strip().endswith("ack") and trace.count("dma 16")==1+bool(now or old)
            assert 225<=int(trace.splitlines()[-1].split()[1])<=246

if __name__=="__main__":
    for v in [1266,1269]:
        for row in [(0,0,0),(1,0,0),(0,1,0),(32,32,0),(33,0,0),(0,0,1),(0,0,2)]:
            run(Path(sys.argv[1]),Path(sys.argv[2]),v,*row)
