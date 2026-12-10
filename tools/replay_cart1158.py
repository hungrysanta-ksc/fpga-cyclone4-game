"""Restore the user battle slot at its wait loop in the reference emulator."""
from play_cart1154 import rom,Path,crc32,ROOT
from probe_mmc1_1063 import MESEN
import struct,os,tempfile,subprocess
OUT=ROOT.parent/'probes/nes-cart1158'
SLOT=Path.home()/'Downloads/f6e5c1a7-100000-1b-Dragon Bal.nsv'
def payload():
    blob=SLOT.read_bytes()
    assert struct.unpack('<9I',blob[:36])==(0x5353454e,1,0xf6e5c1a7,0x100000,1,22280,2,crc32(blob[36:]),crc32(blob[:32]))
    state=blob[36:]
    assert len(state)==22280 and state[8:11]==bytes.fromhex('d9dc4c')
    return state

def replay(frames,controls):
    OUT.mkdir(exist_ok=True)
    raw=rom('zrev').read_bytes()
    assert raw[16+0x7dcd7:16+0x7dcda]==b'\x4c\xd7\xdc'
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        (tmp/'slot.bin').write_bytes(payload())
        (tmp/'battle.nes').write_bytes(raw)
        lua=r"""
local src=assert(io.open("@DIR@/slot.bin","rb")):read("*a")
local out=assert(io.open("@DIR@/ref.log","wb"))
local m=emu.memType
local function bits(i,sh,mask) return (string.unpack("<i8",src,i*8+1)>>sh)&mask end
local function init()
 for _,v in ipairs({{m.nesInternalRam,12040,2048},{m.nesSaveRam,14088,8192},{m.nesMapperRam,776,1024},{m.nesNametableRam,9992,2048},{m.nesSpriteRam,520,256}}) do
  assert(emu.getMemorySize(v[1])>=v[3],v[1])
  for a=0,v[3]-1 do emu.write(a,src:byte(1+v[2]+a),v[1]) end
 end
 for i=0,31 do emu.write(i,src:byte(65+(i%4)*8+(i//4)),m.nesPaletteRam) end
 local function w(a,v) emu.write(a,v,m.nesMemory) end
 for i=0,3 do w(0x5100+(i==0 and 0 or i+1),bits(33,2*i,3)) end
 w(0x5105,bits(33,8,255));w(0x5101,bits(35,50,3));w(0x5113,0)
 for i=0,3 do w(0x5114+i,bits(33,16+i*8,255)) end
 for j=0,11 do
  local i=(j+(bits(35,49,1)==1 and 0 or 8))%12
  w(0x5130,bits(36,32+2*i,3));w(0x5120+i,src:byte(273+i))
 end
 w(0x5130,bits(35,54,3));w(0x5203,bits(35,56,255));w(0x5204,128*bits(36,1,1))
 w(0x2000,bits(5,1,15)*8+bits(5,4,1)*64+bits(12,0,1)*4);w(0x2001,bits(5,5,255))
 w(0x4017,bits(20,19,3)*64)
 local s=emu.getState()
 s["apu.frameCounter.inhibitIRQ"]=bits(20,19,1)==1
 s["apu.frameCounter.irqFlag"]=bits(20,15,1)==1
 s["ppu.videoRamAddr"]=bits(12,1,32767);s["ppu.tmpVideoRamAddr"]=bits(12,16,32767)
 s["ppu.writeToggle"]=bits(12,34,1)==1
 s["cpu.pc"]=0xdcd7;s["cpu.sp"]=bits(1,24,255);s["cpu.ps"]=bits(2,2,255)
 s["cpu.a"]=bits(2,10,255);s["cpu.x"]=bits(2,18,255);s["cpu.y"]=bits(2,26,255)
 emu.setState(s)
end
local f=-1
local regs={}
local hi,last=0,0
local function watch(a,v)
 regs[a]=v
 if a>=0x5120 and a<=0x512b then
  local sh=(a-0x5120)*2
  hi=(hi&~(3<<sh))|(((regs[0x5130] or 0)&3)<<sh)
  last=(a>>3)&1
 end
end
emu.addMemoryCallback(watch,emu.callbackType.write,0x5100,0x5130)
emu.addMemoryCallback(watch,emu.callbackType.write,0x5203,0x5206)
emu.addMemoryCallback(watch,emu.callbackType.write,0x2000,0x2001)
local function save(a)
 local s=emu.getState()
 if s['ppu.scanline']<240 then return end
 local rec=assert(io.open("@DIR@/n"..f..".trace","wb"))
 local function r(a) return regs[a] or 0 end
 rec:write(table.concat({f,a,s['cpu.sp'],s['cpu.ps'],s['cpu.a'],s['cpu.x'],s['cpu.y'],
  r(8192),r(8193),0,0,0,0,0,r(0x5116),s['ppu.videoRamAddr'],s['ppu.tmpVideoRamAddr'],
  s['ppu.scanline'],s['ppu.cycle'],r(0x5100),r(0x5102),r(0x5103),r(0x5104),r(0x5105),r(0x5114),r(0x5115),r(0x5117)},' '),'\n')
 local function dump(kind,n)
  local t={}
  for i=0,n-1 do t[#t+1]=string.char(emu.read(i,kind)) end
  rec:write(table.concat(t))
 end
 dump(m.nesInternalRam,2048);dump(m.nesNametableRam,2048);dump(m.nesSpriteRam,256);dump(m.nesPaletteRam,32)
 rec:write(string.pack('<I4',8192));dump(m.nesSaveRam,8192);rec:write(string.rep(string.char(0),8))
 dump(m.nesMapperRam,1024);rec:write(emu.takeScreenshot());rec:close()
 local mm=assert(io.open("@DIR@/n"..f..".regs","wb"))
 for i=0x5100,0x5206 do mm:write(string.char(r(i))) end
 mm:write(string.pack('<I4B',hi,last));mm:close()
end
emu.addMemoryCallback(function(a)
 if f>=5540 and (f%30<=1 or (f>=5640 and f<=5750)) then save(a) end
end,emu.callbackType.exec,0xcb3b,0xcb3b)

emu.addEventCallback(function() if f>=0 then emu.setInput({@CONTROLS@},0) end end,emu.eventType.inputPolled)
emu.addMemoryCallback(function(a,v)
 if f>=5000 and (a==0x2005 or a==0x2006) then local s=emu.getState();out:write(string.pack("<I2I2I2I2B",f,s["ppu.scanline"]&65535,s["ppu.cycle"],a,v)) end
end,emu.callbackType.write,0x2005,0x2006)
emu.addEventCallback(function()
 if f==-1 then
  init()
  for i=0,3 do watch(0x5100+(i==0 and 0 or i+1),bits(33,2*i,3));watch(0x5114+i,bits(33,16+i*8,255)) end
  for i=0,11 do watch(0x5120+i,src:byte(273+i)) end
  watch(0x5105,bits(33,8,255));watch(0x5101,bits(35,50,3));watch(0x5130,bits(35,54,3));watch(0x5203,bits(35,56,255));watch(0x5204,128*bits(36,1,1))
  hi=bits(36,32,0xffffff);last=bits(35,49,1)
 elseif f>=4980 and f%30==0 then
  local h=assert(io.open("@DIR@/"..f..".png","wb"));h:write(emu.takeScreenshot());h:close()
 end
 f=f+1
 if f==@COUNT@ then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
"""
        p=tmp/'battle.lua'
        p.write_text(lua.replace('@DIR@',tmp.as_posix()).replace('@CONTROLS@',controls).replace('@COUNT@',str(frames)))
        with (OUT/'ref.log').open('wb') as log:
            subprocess.run([MESEN,'--testRunner',p,tmp/'battle.nes','--timeout=300','--doNotSaveSettings',
                '--debug.scriptWindow.allowIoOsAccess=true','--nes.autoConfigureInput=false','--nes.port1.type=NesController',
                '--preferences.overrideSaveDataFolder=true','--preferences.saveDataFolder='+str(tmp)],cwd=tmp,
                env=dict(os.environ,DOTNET_ROOT='C:/works/dotnet',DOTNET_ROOT_X64='C:/works/dotnet'),
                stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=315,check=True)
        from shutil import copyfile
        for item in tmp.glob('n*.*'):
            if item.suffix in ('.trace','.regs'):copyfile(item,OUT/item.name)
        from PIL import Image
        sheet=Image.new('RGB',(8*128,120*((frames-4980+239)//240)))
        for f in range(4980,frames,30):
            img=Image.open(tmp/f'{f}.png')
            sheet.paste(img.resize((128,120)),(128*((f-4980)//30%8),120*((f-4980)//240)))
        sheet.save(OUT/'battle.png')
        (OUT/'writes.bin').write_bytes((tmp/'ref.log').read_bytes())
if __name__=='__main__':
    replay(8100,'right=f>=5580 and f<5590,a=(f<5150 or f>=5616) and f%24<5')
