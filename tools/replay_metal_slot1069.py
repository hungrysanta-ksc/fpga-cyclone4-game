"""Replay the user's name-entry checkpoint in Mesen, independently of PSRAM timing."""
import os
import json
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from prepare_compat1069 import OUT
from probe_mmc1_1063 import MESEN, ROOT
from probe_mixed1067 import CASES

SLOT="5bf40aac-c0000-1a-Metal Max .nsv"

def payload():
    raw=(Path.home()/"Downloads"/SLOT).read_bytes()
    h=struct.unpack_from("<9I",raw)
    assert h[:6]==(0x5353454e,1,CASES[192][1],786432,1,17168)
    assert len(raw)==36+h[5] and h[7:]==(zlib.crc32(raw[36:]),zlib.crc32(raw[:32]))
    return raw[36:]

def main():
    rom=Path.home()/"Downloads/test"/CASES[192][0]
    assert zlib.crc32(rom.read_bytes())==CASES[192][1]
    source=(ROOT/"tests/nes-functional/ff3_battle_reference1047.lua").read_text()
    init=source[source.index("local m=emu.memType"):source.index("-- These two physical snapshots")]
    init=init.replace("11024","6928").replace("13072","8976").replace("784,8192","784,4096").replace("8976,2048","4880,2048")
    init+="""
 local pc=bits(1,0,65535)-3
 assert(pc==0x8223 and emu.read(pc,m.nesMemory)==0x2c)
 assert(emu.read(pc+1,m.nesMemory)==2 and emu.read(pc+2,m.nesMemory)==0x20)
 s["cpu.pc"]=pc;s["cpu.sp"]=bits(1,24,255);s["cpu.ps"]=bits(2,2,255)
 s["cpu.a"]=bits(2,10,255);s["cpu.x"]=bits(2,18,255);s["cpu.y"]=bits(2,26,255)
 emu.setState(s)
end
"""
    with tempfile.TemporaryDirectory(prefix="metal-slot-") as directory:
        temp=Path(directory)
        (temp/"slot.bin").write_bytes(payload())
        lua="""local src=assert(io.open("slot.bin","rb")):read("*a")
local log=assert(io.open("trace.txt","w"))
"""+init+"""
local field=0;local ready=false;local writes=0;local near=0
local bus=assert(io.open("slot-bus.txt","w"))
for base=0x3f7,0x1ff7,0x400 do
 for _,addr in ipairs({base,base+8}) do
  emu.addMemoryCallback(function(a,v)
   if not ready or field<100 then return end
   local s=emu.getState();local y,x=s["ppu.scanline"],s["ppu.cycle"]
   if y==143 and x>=265 and x<=289 then
    local p=emu.convertAddress(a,m.nesPpuMemory,emu.cpuType.nes)
    bus:write(string.format("CHR %d %d %d %04x %x %02x\\n",field,y,x,a,p.address,v))
   end
  end,emu.callbackType.read,addr,addr,emu.cpuType.nes,m.nesPpuMemory)
 end
end
emu.addMemoryCallback(function(a,v)
 if ready then writes=writes+1;local s=emu.getState()
 bus:write(string.format("WRITE %d %04x %02x\\n",field,a,v))
 if s["ppu.scanline"]==143 and math.abs(s["ppu.cycle"]-278)<=12 then near=near+1
  bus:write(string.format("MAP %d %d %d %04x %02x\\n",field,s["ppu.scanline"],s["ppu.cycle"],a,v))
 end end
end,emu.callbackType.write,0x8000,0x9fff)
emu.addEventCallback(function()
 emu.setInput({a=ready and field>=5 and field<9},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 if not ready then init();ready=true;return end
 local p=emu.getScreenBuffer(); local hist={};local checksum=0
 if field==145 then
  local capture=assert(io.open("dialogue.rgb","wb"))
  for i=1,#p do local px=p[i];capture:write(string.char((px>>16)&255,(px>>8)&255,px&255)) end
  capture:close()
 end
 for i=1,#p do local v=p[i];hist[v]=true;checksum=(checksum*31+v)&0xffffffff end
 local n=0;for _ in pairs(hist) do n=n+1 end
 if field%5==0 then log:write(string.format("%d %d %08x %d %d\\n",field,n,checksum,writes,near)) end
 field=field+1
 if field==300 then log:write("END\\n");log:close();bus:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
        # Mesen resolves file I/O relative to its binary on some installations.
        for filename in ("slot.bin","trace.txt","slot-bus.txt","dialogue.rgb"):
            lua=lua.replace('"'+filename+'"',json.dumps((temp/filename).as_posix(),ensure_ascii=False))
        script=temp/"slot.lua";script.write_text(lua,encoding="utf-8")
        def replay(logfile):
            with (OUT/logfile).open("wb") as log:
                subprocess.run([MESEN,"--testRunner",script,rom,"--timeout=120","--doNotSaveSettings",
                            "--debug.scriptWindow.allowIoOsAccess=true","--nes.autoConfigureInput=false",
                            "--nes.port1.type=NesController","--preferences.overrideSaveDataFolder=true",
                            "--preferences.saveDataFolder="+str(temp)],cwd=temp,
                           env=dict(os.environ,DOTNET_ROOT="C:/works/dotnet",DOTNET_ROOT_X64="C:/works/dotnet"),
                           stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=150,check=True)
        replay("metal-slot-mesen.log")
        from PIL import Image
        rgb=(temp/"dialogue.rgb").read_bytes()
        assert len(rgb)==256*240*3
        Image.frombytes("RGB",(256,240),rgb).save(OUT/"metal-slot-field145.png")
        bus=(temp/"slot-bus.txt").read_text().splitlines()
        (OUT/"metal-slot-bus.txt").write_text("\n".join(bus)+"\n")
        words=struct.unpack("<2146Q",payload())
        def bits(i,shift,mask):
            return (words[i]>>shift)&mask
        mode=bits(33,10,3)<<6
        banks=[2*bits(33,39,255),2*bits(33,47,255),bits(33,55,255),bits(34,0,255),
               bits(34,8,255),bits(34,16,255),bits(34,24,63),bits(34,30,63)]
        events=[]
        for i,v in enumerate(banks):
            events.extend([f"0 8000 {mode+i:x}",f"0 8001 {v:x}"])
        events.append(f"0 8000 {mode+bits(33,7,7):x}")
        chr_rom=rom.read_bytes()[16+524288:]
        reads=0
        for line in bus:
            v=line.split()
            if v[0]=="WRITE":events.append(f"0 {v[2]} {v[3]}")
            if v[0]=="CHR":
                off=int(v[5],16)
                assert chr_rom[off]==int(v[6],16)
                events.append(f"2 {v[4]} {off:x}")
                reads+=1
        assert reads==1200
        (OUT/"metal-slot-cart.trace").write_text("\n".join(events)+"\n")
        rows=(temp/"trace.txt").read_text().splitlines()
        assert rows[-1]=="END" and len(rows)==61 and len({r.split()[2] for r in rows[:-1]})>3
        (OUT/"metal-slot-reference.txt").write_text("\n".join(rows)+"\n")
        script.write_text(lua.replace("a=ready and field>=5 and field<9","a=false"),encoding="utf-8")
        replay("metal-slot-noinput.log")
        control=(temp/"trace.txt").read_text().splitlines()
        assert len(control)==len(rows) and control[0]==rows[0]
        different=[int(a.split()[0]) for a,b in zip(rows[:-1],control[:-1]) if a.split()[2]!=b.split()[2]]
        assert different,"A did not change the displayed scene"
        (OUT/"metal-slot-control.txt").write_text("\n".join(control)+"\n")
        print("First displayed difference vs no A at sampled frame",different[0])


if __name__=="__main__":main()
