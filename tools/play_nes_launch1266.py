# SPDX-License-Identifier: MIT
"""First ARM SEAL on the linked reset-vector ROM, without changing PC or WRAM."""
from replay_nes_phase1263 import cart,contents,Path,sys,tempfile
import subprocess,shutil

SCRIPT=r"""
local root="ROOT/"
local mt,cb=emu.memType,emu.callbackType
local f=assert(io.open(root.."boot.log","w"))
local packets=assert(io.open(root.."arrivals.tsv"))
local expect=assert(io.open(root.."receipts.bin","rb"))
local p,t,i,r,ack,token,got=nil,nil,0,0,{},{},false
local function log(...)
 local s=emu.getState()
 f:write(s.masterClock," ",s.frameCount," ",s["ppu.scanline"]," ",table.concat({...}," "),"\n");f:flush()
end
local dead=false
local published=nil
local function hook(fn,kind,a,b)
 emu.addMemoryCallback(function(...)
   if dead then return end
   if published then return 0 end
   local ok,v=pcall(fn,...)
   if not ok then dead=true;log("error",tostring(v));emu.stop(1);return end
   return v
 end,kind,a,b)
end
local function unhex(s)return (s:gsub("%x%x",function(x)return string.char(tonumber(x,16))end))end
local function word(s,x)return (string.unpack("<I2",s,x+1))end
local function cmp(addr,mem,bytes)
 for j=1,#bytes do assert(emu.read(addr+j-1,mem)==bytes:byte(j),string.format("memory %x",addr+j-1))end
end
local part,tiles={[2]="",[3]="",[4]="",[5]=""},{}
local function advance()
 local line=assert(packets:read("*l"))
 local a,b=line:match("^(%x+)\t(%x*)$")
 p=unhex(a);t=unhex(b);i=i+1;r=0;ack={};token={};got=false
 local op,k=p:byte(1,2)
 assert(word(p,8)==1 and word(p,2)==i-1)
 if op==2 then
  assert(#part[k]==word(p,10))
  part[k]=part[k]..p:sub(17)
 elseif op==7 then
  assert(#t==word(p,14))
  tiles[#tiles+1]={(k==0 and 0 or 0x4000)+word(p,10),t}
 end
 log("offer",i,op,k,#p,#t)
end
hook(function(a)
 if a==0x6000 then
  if not p then advance()end
  return 1
 end
 if a==0x6001 then return 0 end
 if a==0x6004 then return p and #p or 0 end
 return 0
end,cb.read,0x6000,0x6005)
hook(function()return 0 end,cb.read,0x4218,0x4219)
hook(function(a)return assert(p:byte(a-0x400000+1))end,cb.read,0x400000,0x4000ff)
hook(function(a)
 local desc=string.char(1,p:byte(2))..p:sub(15,16)..p:sub(11,12)..p:sub(9,10)..p:sub(17,20)
 return desc:byte(a-0x6040+1)
end,cb.read,0x6040,0x604b)
hook(function(a)assert(a==0x400800+r and r<#t);r=r+1;return t:byte(r)end,cb.read,0x400800,0x400fff)
hook(function(a,v)
 if a==0x6050 then
   assert(v==165 and string.char(table.unpack(token))==p:sub(17,20) and r==#t and not got)
   got=true
 else token[a-0x604c+1]=v end
end,cb.write,0x604c,0x6050)
hook(function(a,v)
 if a==0x601c then
  log("ack",i,ack[1] or -1)
  assert(v==165 and string.char(table.unpack(ack))==expect:read(12),"ACK")
  if p:byte(1)==7 then assert(got) end
  if p:byte(1)==3 then
   local line=emu.getState()["ppu.scanline"]
   assert(ack[1]==1 and emu.read(0x1025,mt.snesWorkRam)==3 and line>=225 and line<=246)
   assert(#part[2]==4096 and #part[3]==512 and #part[4]==544 and #part[5]==word(p,26))
   cmp(0x15000,mt.snesWorkRam,part[2]);cmp(0x6000,mt.snesVideoRam,part[2])
   cmp(0,mt.snesCgRam,part[3]);cmp(0,mt.snesSpriteRam,part[4])
   cmp(0x16500,mt.snesWorkRam,part[5])
   for _,a in ipairs(tiles)do cmp(a[1],mt.snesVideoRam,a[2])end
   log("display",i,#tiles,#part[5]);published=emu.getState().frameCount;return
  end
  p=nil
 else ack[a-0x6010+1]=v end
end,cb.write,0x6010,0x601c)
hook(function(a,v)log("status",v)end,cb.write,0x1025,0x1025)
emu.addEventCallback(function()
 if published and emu.getState().frameCount>=published+1 then
  local pixels=emu.getScreenBuffer()
  local hist={}
  for j=1,#pixels do hist[pixels[j]]=(hist[pixels[j]] or 0)+1 end
  local colors=0
  for _ in pairs(hist)do colors=colors+1 end
  log("visible",#pixels,colors)
  dead=true;emu.stop(colors>1 and 0 or 1);return
 end
 if not dead and emu.getState().frameCount>120 then log("timeout",i);emu.stop(1)end
end,emu.eventType.endFrame)
"""

def run(root,mesen,src,name):
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        for f in ("arrivals.tsv","receipts.bin"):shutil.copy(root/src/f,wd)
        (wd/"test.lua").write_text(SCRIPT.replace("ROOT",wd.as_posix()))
        (wd/"sink.sfc").write_bytes(cart(contents(root/"fit03/inputs")))
        with (root/(name+".log")).open("wb") as log:
            res=subprocess.run([mesen,"--testRunner",wd/"test.lua",wd/"sink.sfc","--timeout=45",
                "--doNotSaveSettings","--enableStdout","--debug.scriptWindow.allowIoOsAccess=true"],
                cwd=wd,stdout=log,stderr=subprocess.STDOUT,timeout=60,creationflags=subprocess.CREATE_NO_WINDOW)
        trace=(wd/"boot.log").read_text()
        (root/(name+".txt")).write_text(trace)
        print(trace[-280:])
        assert res.returncode==0 and " display " in trace

if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
