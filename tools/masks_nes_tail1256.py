# SPDX-License-Identifier: MIT
"""Exercise the exact raw routine with deterministic WRAM/VRAM on a forced-blank test cart."""
from pathlib import Path
import json,subprocess,tempfile,os,sys
from build_nes_tail1256 import cart,contents,decode

LUA="""
local w,v=emu.memType.snesWorkRam,emu.memType.snesVideoRam
local cases={}
for bank=0,1 do
 for width=1,2 do
  for mask=0,(1<<(3*width))-1 do cases[#cases+1]={bank,width,mask,1} end
  cases[#cases+1]={bank,width,0,2}
 end
end
local i,expected,dest=0,{},0
local function word(a,n)
 emu.write(a,n&255,w);emu.write(a+1,n>>8,w)
end
local function step()
 if i>0 then
  for k=0,2047 do
   local actual=emu.read(dest+k,v)
   if actual~=expected[k] then
    error(string.format("case %d byte %x got %x expected %x",i,k,actual,expected[k]))
   end
  end
 end
 if i==#cases then
  local f=assert(io.open(RESULT,"w"));f:write(i);f:close();emu.stop(0);return
 end
 i=i+1
 local bank,width,mask,clear=table.unpack(cases[i])
 dest=0x5000+0x4000*bank
 word(0x1020,0x8000*bank);word(0x1240,width);word(0x125c,clear)
 word(0x78,mask);word(0x70,dest);word(0x1236,0)
 for k=0,2047 do expected[k]=0x5a;emu.write(dest+k,0x5a,v) end
 for plane=0,2 do
  for y=0,width-1 do
   local r=plane*width+y
   for b=0,63 do
    local value=(r*71+b*29+i)&255
    emu.write(0x16961+bank*0x8000+r*64+b,value,w)
    if mask&(1<<r)==0 then expected[(b>>1)*64+plane*16+2*y+(b&1)]=value end
   end
  end
 end
 if clear==2 then
  for y=0,width-1 do for t=0,31 do expected[t*64+48+2*y]=255 end end
 end
end
emu.addMemoryCallback(function()
 local ok,err=pcall(step)
 if not ok then emu.log(err);emu.stop(1) end
end,emu.callbackType.exec,0x7e1c00,0x7e1c00)
emu.addMemoryCallback(function() return 0 end,emu.callbackType.read,0x6001,0x6001)
"""

TAIL="""
local w=emu.memType.snesWorkRam
local i,transfers=0,0
local cases={{512,544,1,2,2},{2,112,1,2,2},{2,112,0,2,2},{512,544,1,1,2},{512,544,1,2,1}}
local function word(a,n)
 emu.write(a,n&255,w);emu.write(a+1,n>>8,w)
end
local function step()
 if i>0 then
  assert(transfers==(i<=2 and 2 or 0),"descriptor guard")
  if i<=2 then
   local pal,oam=table.unpack(cases[i])
   for k=0,511 do
    local v=k<pal and ((k+13)&(k%2==1 and 127 or 255)) or 0
    assert(emu.read(k,emu.memType.snesCgRam)==v,"palette "..k)
   end
   for k=0,543 do
    local v=k<oam and ((k+77)&255) or 0
    assert(emu.read(k,emu.memType.snesSpriteRam)==v,"OAM "..k)
   end
  end
 end
 if i==#cases then
  local f=assert(io.open(RESULT,"w"));f:write(i);f:close();emu.stop(0);return
 end
 i=i+1;transfers=0
 local pal,oam,t1,t2,n=table.unpack(cases[i])
 word(0x1026,n);word(0x1100,0x6000);word(0x1108,0x6200)
 word(0x1104,pal);word(0x110c,oam);word(0x1106,t1);word(0x110e,t2)
 for k=0,511 do emu.write(0x16000+k,(k+13)&255,w);emu.write(k,0,emu.memType.snesCgRam) end
 for k=0,543 do emu.write(0x16200+k,(k+77)&255,w);emu.write(k,0,emu.memType.snesSpriteRam) end
end
emu.addMemoryCallback(function()
 local ok,err=pcall(step)
 if not ok then emu.log(err);emu.stop(1) end
end,emu.callbackType.exec,0x7e1c00,0x7e1c00)
emu.addMemoryCallback(function() transfers=transfers+1 end,emu.callbackType.write,0x420b,0x420b)
"""

def test(root,mesen,tail=False,*,custom=None):
    image=bytearray(cart(contents(root/"fit01/inputs")))
    # A dedicated reset stub moves the unmodified receiver to $7e2000
    # plus an eight-byte loop at $7e1c00. Restore DB=0 for MMIO.
    code=decode(image)
    image[0x2000:0x2000+len(code)]=code
    if custom:
        loop,script,name,count=custom
        assert len(loop)==8
        image[0x1ff8:0x2000]=loop
    else:
        script,name,count=(TAIL,'descriptors.log',5) if tail else (LUA,'masks.log',148)
    if tail:
        # Return immediately at the post-DMA boundary, without PPU publication.
        image[0x2ce4]=0x60
        image[0x1ff8:0x2000]=bytes.fromhex("c220205c2c80f9ea")
    elif not custom:image[0x1ff8:0x2000]=bytes.fromhex("a57020de3180f9ea")
    stub=bytes.fromhex("78 18 fb c230 a2ff1f 9a a2ff9f a0071c a90700 44 7e00 "
                       "a200a0 a00020 a9b31a 54 7e00 4b ab 5c001c7e")
    image[:len(stub)]=stub
    image[0x7ffc:0x7ffe]=bytes.fromhex("0080")
    assert image[0x1bff]==255
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        (wd/"test.sfc").write_bytes(image)
        (wd/"test.lua").write_text("local RESULT="+json.dumps((wd/"result").as_posix())+"\n"+script)
        with (root/name).open("wb") as log:
            proc=subprocess.run([str(mesen),"--testRunner",str(wd/"test.lua"),str(wd/"test.sfc"),
                "--timeout=30","--doNotSaveSettings","--enableStdout","--snes.disableFrameSkipping=true",
                "--debug.scriptWindow.allowIoOsAccess=true","--debug.scriptWindow.scriptTimeout=15"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW,
                env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"))
        if custom and (wd/"result.trace").exists():
            (root/(name+".trace")).write_bytes((wd/"result.trace").read_bytes())
        assert not proc.returncode and int((wd/"result").read_text())==count

def run(root,mesen):
    test(root,mesen)
    test(root,mesen,True)
    (root/"masks.json").write_text(json.dumps(dict(cases=148,descriptor_cases=5,bytes_per_case=2048)))

if __name__=="__main__":run(*map(Path,sys.argv[1:]))
