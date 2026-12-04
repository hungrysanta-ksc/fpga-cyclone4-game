"""Check the fitted client's mask conversion and $212e write on a real SNES PPU model."""
import json
import os
import subprocess
import tempfile
from pathlib import Path
from build_nes_trace_replay import Code
from prepare_compat1070 import OUT
from probe_mmc1_1063 import MESEN


def run(OUT=OUT):
    target = OUT / "window"
    target.mkdir(exist_ok=True)
    temp=tempfile.TemporaryDirectory(prefix="clip1070-")
    work=Path(temp.name)
    rom = bytearray((OUT/"client/sink165.sfc").read_bytes())
    body = (OUT/"client/body.bin").read_bytes()
    direct = bytes.fromhex("ad 3a 12 8d 2e 21 60")
    assert body.count(direct)==1
    c=Code(0xb000)
    c.emit(0x78,0x18,0xfb,0xc2,0x30,0xa2,0xff,0x1f,0x9a,0xe2,0x20)
    for address,value in ((0x2100,128),(0x4200,0),(0x420c,0),(0x2105,0),(0x2107,8),
                          (0x210b,0),(0x2101,1),(0x212c,17),(0x212d,0),
                          (0x2123,2),(0x2125,2),(0x2126,0),(0x2127,7),
                          (0x2130,0),(0x2131,0),(0x2115,128)):
        c.store(address,value)
    data=bytearray()
    def transfer(port,mode,payload):
        offset=0xc000+len(data)
        data.extend(payload)
        for a,v in ((0x4300,mode),(0x4301,port),(0x4302,offset&255),(0x4303,offset>>8),
                    (0x4304,0),(0x4305,len(payload)&255),(0x4306,len(payload)>>8),(0x420b,1)):
            c.store(a,v)
    def vram(word,payload):
        c.store(0x2116,word&255);c.store(0x2117,word>>8);transfer(0x18,1,payload)
    vram(0,bytes([255,0])*8)
    vram(0x800,bytes(2048))
    vram(0x2000,bytes([255,0])*8+bytes(16))
    cg=bytearray(512)
    cg[2:4]=bytes([31,0]);cg[258:260]=bytes([0xe0,3])
    c.store(0x2121,0);transfer(0x22,2,cg)
    oam=bytearray(544)
    for i in range(128):oam[4*i+1]=240
    oam[:4]=bytes([4,40,0,0x30])
    c.store(0x2102,0);c.store(0x2103,0);transfer(4,0,oam)
    # Reject unsupported high-byte flags and partial descriptors even when
    # the low bits individually look like a valid left-edge combination.
    c.emit(0xc2,0x20)
    for invalid in (0,0x10,0x1b,0x38,0x11a):
        c.emit(0xa9,invalid&255,invalid>>8,0x22,0x40,0x9a,0,0x90,2,0x80,0xfe)
    c.emit(0xe2,0x20)
    for i,mask in enumerate((0x18,0x1a,0x1c,0x1e)):
        name=str(i)
        c.label("active"+name);c.absolute(0xad,0x4212);c.branch(0x30,"active"+name)
        c.label("blank"+name);c.absolute(0xad,0x4212);c.branch(0x10,"blank"+name)
        c.emit(0xc2,0x20,0xa9,mask,0,0x22,0x40,0x9a,0,0xb0,2,0x80,0xfe)
        c.absolute(0x8d,0x123a);c.emit(0xe2,0x20,0x20,0,0xbe)
        c.store(0x2100,15);c.store(0x7000,i+1)
        c.label("wait"+name);c.absolute(0xad,0x6000);c.emit(0xc9,i+1);c.branch(0xd0,"wait"+name)
    c.emit(0x80,0xfe)
    code=c.finish()
    rom[0x3000:0x3000+len(code)]=code
    rom[0x3e00:0x3e00+len(direct)]=body[body.index(direct):body.index(direct)+len(direct)]
    rom[0x4000:0x4000+len(data)]=data
    rom[0x7ffc:0x7ffe]=bytes([0,0xb0])
    (work/"fixture.sfc").write_bytes(rom)
    lua="""local stage,checked,stamp=0,0,0
emu.addMemoryCallback(function()return checked end,emu.callbackType.read,0x6000,0x6000)
emu.addMemoryCallback(function(a,v)stage=v;stamp=emu.getState().frameCount end,emu.callbackType.write,0x7000,0x7000)
local result=assert(io.open(OUT..'/pixels.txt','w'))
emu.addEventCallback(function()
 if stage>checked and emu.getState().frameCount>stamp+1 then
  local b=emu.getScreenBuffer(); local w=emu.getScreenSize().width
  local y=51
  for x=0,15 do result:write(string.format('%06x ', b[y*w+x+1]&0xffffff)) end
  result:write(string.char(10));result:flush();checked=stage
  if checked==4 then result:close();emu.stop(0) end
 end
end,emu.eventType.endFrame)"""
    script=work/"capture.lua"
    script.write_text("local OUT="+json.dumps(work.as_posix(),ensure_ascii=False)+"\n"+lua,encoding="utf8")
    env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet")
    with (target/"mesen.log").open("wb") as log:
        subprocess.run([MESEN,"--testRunner",script,work/"fixture.sfc","--timeout=25","--doNotSaveSettings",
                        "--enableStdout","--snes.disableFrameSkipping=true","--debug.scriptWindow.allowIoOsAccess=true"],
                       env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
    (target/"pixels.txt").write_bytes((work/"pixels.txt").read_bytes())
    rows=[[int(v,16) for v in line.split()] for line in (target/"pixels.txt").read_text().splitlines()]
    assert len(rows)==4
    for mask,row in zip((0x18,0x1a,0x1c,0x1e),rows):
        expected=[0x00ff00 if 4<=x<12 and (x>=8 or mask&4) else 0xff0000 if x>=8 or mask&2 else 0 for x in range(16)]
        assert row==expected,(mask,row,expected)
    return rows

if __name__=="__main__":run()
